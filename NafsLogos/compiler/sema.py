from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterator

from . import ast_nodes as ast
from .lexer import FAULT_KINDS, FRAMES, ONTOLOGIES

NUMERIC_TYPES = frozenset({"int", "word", "bool", "hyle", "byte", "usize", "isize", "str"})
INT_TYPES = frozenset({"int", "word", "bool", "hyle", "byte", "usize", "isize"})
LEDGER_FIELDS = frozenset({"debit", "credit", "balance", "live"})
MUTABLE_ONTOLOGIES = frozenset({"pathos"})
FAULT_CODES = {
    "inqisam": "E_SEMA_INQISAM",
    "iflas": "E_SEMA_IFLAS",
    "khasara": "E_SEMA_KHASARA",
    "aporia": "E_SEMA_APORIA",
}
IMMUTABLE_ONTOLOGIES = frozenset({"ananke", "energeia", "morphe"})


class SemanticError(Exception):
    def __init__(self, code: str, message: str, line: int, col: int):
        super().__init__(f"{code} {line}:{col} {message}")
        self.code = code
        self.message = message
        self.line = line
        self.col = col


@dataclass
class Symbol:
    name: str
    kind: str
    type_name: str
    ontology: str | None
    mutable: bool
    node: ast.Node | None = None
    scope: str = ""


@dataclass
class LedgerState:
    name: str
    ontology: str
    debit: int | None = 0
    credit: int | None = 0
    live: int | None = 0
    dynamic: bool = False
    node: ast.DaftarDecl | None = None

    @property
    def balanced(self) -> bool | None:
        if self.dynamic:
            return None
        if self.debit is None or self.credit is None:
            return None
        return self.debit == self.credit and self.live == 0


@dataclass
class ContractState:
    node: ast.Muqawala
    params: dict[str, Symbol]
    return_type: str
    obligations: tuple[str, ...]


@dataclass
class FunctionState:
    node: ast.Mashru
    params: dict[str, Symbol]
    return_type: str | None
    contracts: tuple[str, ...]
    scope: Scope
    has_return: bool = False
    budget: int | None = None
    spent: int | None = 0


@dataclass
class OperatorSite:
    frame: str
    op: str
    result_type: str
    line: int


@dataclass
class Scope:
    kind: str
    parent: Scope | None
    frame: str = "ego"
    symbols: dict[str, Symbol] = field(default_factory=dict)
    budget: int | None = None
    budget_known: bool = True
    spent: int | None = 0

    def lookup(self, name: str) -> Symbol | None:
        scope: Scope | None = self
        while scope is not None:
            if name in scope.symbols:
                return scope.symbols[name]
            scope = scope.parent
        return None

    def lookup_scope(self, name: str) -> Scope | None:
        scope: Scope | None = self
        while scope is not None:
            if name in scope.symbols:
                return scope
            scope = scope.parent
        return None


@dataclass
class Analysis:
    program: ast.Program
    entry_scope: Scope
    contracts: dict[str, ContractState]
    functions: dict[str, FunctionState]
    ledgers: dict[str, LedgerState]
    operators: list[OperatorSite]
    frames: list[str]
    budgets: dict[str, int | None]
    budget_usage: dict[str, int | None]

    def contract(self, name: str) -> ContractState | None:
        return self.contracts.get(name)

    def function(self, name: str) -> FunctionState | None:
        return self.functions.get(name)


class Analyzer:
    def __init__(self, program: ast.Program):
        self.program = program
        self.entry_scope = Scope("entry", None, frame="ego")
        self.scope = self.entry_scope
        self.frame = "ego"
        self.contracts: dict[str, ContractState] = {}
        self.functions: dict[str, FunctionState] = {}
        self.ledgers: dict[str, LedgerState] = {}
        self.operators: list[OperatorSite] = []
        self.frames: list[str] = ["ego"]
        self.current_function: FunctionState | None = None
        self.loop_limits: list[int | None] = []
        self.in_loop = 0
        self.in_contract = 0
        self.budget_frames: list[str] = ["entry"]
        self.budgets: dict[str, int | None] = {"entry": None}

    def _fail(self, code: str, message: str, node: ast.Node | None = None) -> None:
        line = getattr(node, "line", 0) if node is not None else 0
        col = getattr(node, "col", 0) if node is not None else 0
        raise SemanticError(code, message, line, col)

    def _set_frame(self, frame: str, node: ast.Node) -> None:
        if frame not in FRAMES:
            self._fail("E_SEMA_FRAME", f"unknown frame {frame!r}", node)
        self.frame = frame
        self.scope.frame = frame
        if not self.frames or self.frames[-1] != frame:
            self.frames.append(frame)

    def _push_scope(self, kind: str, parent: Scope | None = None) -> Scope:
        scope = Scope(kind, self.scope if parent is None else parent, frame=self.frame)
        scope.budget = None
        self.budget_frames.append(kind)
        return scope

    def _enter_scope(self, kind: str, parent: Scope | None = None) -> Scope:
        previous = self.scope
        self.scope = self._push_scope(kind, previous if parent is None else parent)
        return previous

    def _leave_scope(self, previous: Scope) -> None:
        self.scope = previous
        if len(self.budget_frames) > 1:
            self.budget_frames.pop()

    def _declare(self, symbol: Symbol) -> None:
        existing = self.scope.symbols.get(symbol.name)
        if existing is not None:
            self._fail("E_SEMA_DUPLICATE", f"duplicate declaration {symbol.name!r}", symbol.node)
        self.scope.symbols[symbol.name] = symbol

    def _lookup(self, name: str, node: ast.Node) -> Symbol:
        symbol = self.scope.lookup(name)
        if symbol is None:
            self._fail("E_SEMA_UNDEFINED", f"undefined name {name!r}", node)
        return symbol

    def _type_of(self, expr: ast.Expr, guard: bool = False) -> str:
        if isinstance(expr, ast.IntLit):
            return "int"
        if isinstance(expr, ast.BoolLit):
            return "bool"
        if isinstance(expr, ast.StringLit):
            return "str"
        if isinstance(expr, ast.Name):
            if expr.value == "ananke":
                return "int"
            symbol = self._lookup(expr.value, expr)
            if symbol.kind == "ledger":
                return "ledger"
            if symbol.kind == "function":
                return "function"
            return symbol.type_name
        if isinstance(expr, ast.FieldAccess):
            base_type = self._type_of(expr.base)
            if base_type != "ledger":
                self._fail("E_SEMA_LEDGER", "field access requires a daftar ledger", expr)
            if expr.field_name not in LEDGER_FIELDS:
                self._fail("E_SEMA_LEDGER", f"unknown ledger field {expr.field_name!r}", expr)
            return "int"
        if isinstance(expr, ast.Call):
            return self._call_type(expr, guard)
        if isinstance(expr, ast.UnaryExpr):
            return self._unary_type(expr)
        if isinstance(expr, ast.BinaryExpr):
            return self._binary_type(expr, guard)
        self._fail("E_SEMA_TYPE", f"unknown expression {type(expr).__name__}", expr)
        raise AssertionError

    def _numeric(self, type_name: str, node: ast.Node) -> None:
        if type_name not in NUMERIC_TYPES:
            self._fail("E_SEMA_TYPE", f"expected numeric type, found {type_name}", node)

    def _compatible(self, expected: str | None, actual: str, node: ast.Node) -> None:
        if expected is None or expected == "void":
            return
        if expected == actual:
            return
        if expected in INT_TYPES and actual in INT_TYPES:
            return
        if expected in {"any", "eidos", "ousia", "pathos"}:
            return
        self._fail("E_SEMA_TYPE", f"expected {expected}, found {actual}", node)

    def _unary_type(self, expr: ast.UnaryExpr) -> str:
        operand_type = self._type_of(expr.operand)
        if expr.op == "khaos":
            if self.frame != "id":
                self._fail("E_SEMA_KHAOS", "khaos dereference is forbidden outside the id frame", expr)
            self._numeric(operand_type, expr.operand)
            return "word"
        if expr.op == "!":
            return "bool"
        self._numeric(operand_type, expr.operand)
        self.operators.append(OperatorSite(self.frame, expr.op, operand_type, expr.line))
        return operand_type

    def _binary_type(self, expr: ast.BinaryExpr, guard: bool) -> str:
        left = self._type_of(expr.left, guard)
        right = self._type_of(expr.right, guard)
        op = expr.op
        if op in {"&&", "||"}:
            return "bool"
        if op == "->":
            result = right
            self.operators.append(OperatorSite(self.frame, op, result, expr.line))
            return result
        if op == "~=":
            if not isinstance(expr.left, ast.Name):
                self._fail("E_SEMA_ANANKE", "~= requires a mutable pathos name", expr)
            symbol = self._lookup(expr.left.value, expr.left)
            if not symbol.mutable or symbol.ontology not in MUTABLE_ONTOLOGIES:
                self._fail(
                    "E_SEMA_ANANKE",
                    f"inqisam: ~= requires pathos state, {symbol.name!r} is {symbol.ontology or 'immutable'}",
                    expr,
                )
            self._compatible(symbol.type_name, right, expr.right)
            return "bool"
        self._numeric(left, expr.left)
        self._numeric(right, expr.right)
        if op in {"==", "!=", "<", "<=", ">", ">="}:
            result = "bool"
        else:
            if op not in {"+", "-", "*", "/"}:
                self._fail("E_SEMA_TYPE", f"unsupported operator {op!r}", expr)
            result = "int"
            if self.frame == "superego" and op == "/":
                if isinstance(expr.right, ast.IntLit) and expr.right.value == 0:
                    self._fail("E_SEMA_INQISAM", "superego ratio split by zero", expr.right)
            if self.frame == "superego" and op == "+":
                if left == "ledger" or right == "ledger":
                    self._fail("E_SEMA_TYPE", "ledger value must be projected through a field", expr)
        self.operators.append(OperatorSite(self.frame, op, result, expr.line))
        return result

    def _binding_type(self, arg: ast.Argument, guard: bool = False) -> str:
        return self._type_of(arg.value, guard)

    def _call_type(self, expr: ast.Call, guard: bool = False) -> str:
        callee = expr.callee
        if callee == "logos":
            if len(expr.args) != 1 or expr.args[0].name is not None:
                self._fail("E_SEMA_ARITY", "logos takes exactly one positional argument", expr)
            arg_type = self._type_of(expr.args[0].value, guard)
            self._numeric(arg_type, expr.args[0].value)
            return "bool"
        if callee in {"chronos", "entelecheia"}:
            if len(expr.args) != 1:
                self._fail("E_SEMA_ARITY", f"{callee} takes one argument", expr)
            arg_type = self._type_of(expr.args[0].value, guard)
            return arg_type
        function = self.functions.get(callee)
        if function is None:
            symbol = self.scope.lookup(callee)
            if symbol is not None and symbol.kind == "function":
                function = self.functions.get(callee)
            if function is None:
                self._fail("E_SEMA_UNDEFINED", f"unknown callable {callee!r}", expr)
        supplied: dict[str, ast.Argument] = {}
        positionals: list[ast.Argument] = []
        for arg in expr.args:
            if arg.name is None:
                positionals.append(arg)
            else:
                if arg.name in supplied:
                    self._fail("E_SEMA_ARITY", f"duplicate argument {arg.name!r}", arg)
                supplied[arg.name] = arg
        param_names = list(function.params)
        if len(positionals) > len(param_names):
            self._fail("E_SEMA_ARITY", f"{callee} expects {len(param_names)} arguments", expr)
        for index, arg in enumerate(positionals):
            self._compatible(function.params[param_names[index]].type_name, self._binding_type(arg, guard), arg)
        for name, arg in supplied.items():
            symbol = function.params.get(name)
            if symbol is None:
                self._fail("E_SEMA_CONTRACT", f"unknown argument {name!r} for {callee}", arg)
            if name in param_names[: len(positionals)]:
                self._fail("E_SEMA_ARITY", f"argument {name!r} supplied twice", arg)
            self._compatible(symbol.type_name, self._binding_type(arg, guard), arg)
        required = [n for n, s in function.params.items() if s.ontology != "ananke"]
        for name in required:
            if name not in supplied and name not in param_names[: len(positionals)]:
                self._fail("E_SEMA_CONTRACT", f"missing contract argument {name!r}", expr)
        return function.return_type or "void"

    def analyze(self) -> Analysis:
        self.scope = self.entry_scope
        self._analyze_entry(self.program.entry)
        for name, ledger in self.ledgers.items():
            if ledger.debit is None or ledger.credit is None:
                ledger.dynamic = True
        return Analysis(
            program=self.program,
            entry_scope=self.entry_scope,
            contracts=self.contracts,
            functions=self.functions,
            ledgers=self.ledgers,
            operators=self.operators,
            frames=self.frames,
            budgets=dict(self.budgets),
            budget_usage={name: ledger.credit for name, ledger in self.ledgers.items()},
        )

    def _analyze_entry(self, entry: ast.EntryRitual) -> None:
        if entry.ontology != "mudir":
            self._fail("E_SEMA_ENTRY", "entry ousia must be mudir", entry)
        for stmt in entry.body:
            self._analyze_statement(stmt)

    def _analyze_statement(self, stmt: ast.Stmt) -> None:
        if isinstance(stmt, ast.FrameShift):
            self._set_frame(stmt.target, stmt)
            if stmt.kairos is not None:
                t = self._type_of(stmt.kairos)
                self._numeric(t, stmt.kairos)
            return
        if isinstance(stmt, ast.Sharika):
            previous = self._enter_scope("sharika")
            saved_frame = self.frame
            for child in stmt.body:
                self._analyze_statement(child)
            self.frame = saved_frame
            self._leave_scope(previous)
            return
        if isinstance(stmt, ast.DaftarDecl):
            if stmt.name in self.ledgers:
                self._fail("E_SEMA_DUPLICATE", f"duplicate ledger {stmt.name!r}", stmt)
            symbol = Symbol(
                stmt.name,
                "ledger",
                "ledger",
                stmt.ontology,
                True,
                stmt,
                self.scope.kind,
            )
            self._declare(symbol)
            state = LedgerState(stmt.name, stmt.ontology, node=stmt)
            self.ledgers[stmt.name] = state
            saved_frame = self.frame
            for child in stmt.body:
                self._analyze_statement(child)
            self.frame = saved_frame
            return
        if isinstance(stmt, ast.Muqawala):
            self._analyze_contract(stmt)
            return
        if isinstance(stmt, ast.Mashru):
            self._analyze_function(stmt)
            return
        if isinstance(stmt, ast.StateBind):
            self._analyze_state(stmt)
            return
        if isinstance(stmt, ast.LedgerOp):
            self._analyze_ledger_op(stmt)
            return
        if isinstance(stmt, ast.RaasmalDecl):
            self._analyze_budget(stmt)
            return
        if isinstance(stmt, ast.ControlFlow):
            self._analyze_control(stmt)
            return
        if isinstance(stmt, ast.ThymosLoop):
            self._analyze_loop(stmt)
            return
        if isinstance(stmt, ast.KhatarBlock):
            if stmt.fault_kind is not None and stmt.fault_kind not in FAULT_KINDS:
                self._fail("E_SEMA_FAULT", f"unknown fault kind {stmt.fault_kind!r}", stmt)
            saved_frame = self.frame
            for child in stmt.body:
                self._analyze_statement(child)
            self.frame = saved_frame
            return
        if isinstance(stmt, ast.TelosArbah):
            t = self._type_of(stmt.value)
            if self.current_function is not None:
                self.current_function.has_return = True
                if self.current_function.return_type is not None:
                    self._compatible(self.current_function.return_type, t, stmt)
            return
        if isinstance(stmt, ast.AletheiaAssert):
            t = self._type_of(stmt.condition)
            self._numeric(t, stmt.condition)
            if isinstance(stmt.condition, ast.BoolLit) and not stmt.condition.value:
                self._fail("E_SEMA_ALETHEIA", "aletheia invariant is statically false", stmt)
            return
        if isinstance(stmt, ast.Assignment):
            symbol = self._lookup(stmt.target, stmt)
            if not symbol.mutable and symbol.ontology == "ananke":
                self._fail(
                    "E_SEMA_ANANKE",
                    f"inqisam: {stmt.target!r} is ananke and cannot be mutated",
                    stmt,
                )
            if not symbol.mutable and symbol.ontology != "ananke":
                self._fail(
                    "E_SEMA_MORPHE",
                    f"{stmt.target!r} is {symbol.ontology or 'fixed'} and cannot be mutated",
                    stmt,
                )
            if stmt.op == "~=" and symbol.ontology not in MUTABLE_ONTOLOGIES:
                self._fail(
                    "E_SEMA_ANANKE",
                    f"inqisam: ~= requires pathos state, {stmt.target!r} is {symbol.ontology or 'plain'}",
                    stmt,
                )
            t = self._type_of(stmt.value)
            self._compatible(symbol.type_name, t, stmt.value)
            return
        if isinstance(stmt, ast.NomosLaw):
            t = self._type_of(stmt.condition, guard=True)
            self._numeric(t, stmt.condition)
            if isinstance(stmt.condition, ast.BoolLit) and not stmt.condition.value:
                self._fail("E_SEMA_NOMOS", "nomos law is statically false", stmt)
            return
        if isinstance(stmt, ast.TheoriaTrace):
            for value in stmt.values:
                self._type_of(value)
            return
        if isinstance(stmt, ast.DialogosRead):
            symbol = self._lookup(stmt.target, stmt)
            if symbol.kind != "state" or symbol.ontology != "pathos" or not symbol.mutable:
                self._fail(
                    "E_SEMA_DIALOGOS",
                    f"dialogos target {stmt.target!r} must be mutable pathos state",
                    stmt,
                )
            if symbol.type_name not in {"int", "str", "void"}:
                self._fail(
                    "E_SEMA_DIALOGOS",
                    f"dialogos target {stmt.target!r} must be int or str",
                    stmt,
                )
            return
        if isinstance(stmt, ast.Katharsis):
            symbol = self.scope.lookup(stmt.ledger)
            if symbol is None or symbol.kind != "ledger":
                self._fail("E_SEMA_LEDGER", f"unknown daftar ledger {stmt.ledger!r}", stmt)
            return
        if isinstance(stmt, ast.Syllogismos):
            for branch in stmt.branches:
                t = self._type_of(branch.condition, guard=True)
                self._numeric(t, branch.condition)
                saved_frame = self.frame
                previous = self._enter_scope("kategoria")
                for child in branch.body:
                    self._analyze_statement(child)
                self._leave_scope(previous)
                self.frame = saved_frame
            if stmt.orelse is not None:
                saved_frame = self.frame
                previous = self._enter_scope("heteron")
                for child in stmt.orelse:
                    self._analyze_statement(child)
                self._leave_scope(previous)
                self.frame = saved_frame
            return
        if isinstance(stmt, ast.Say):
            for value in stmt.values:
                self._type_of(value)
            return
        if isinstance(stmt, ast.FaultRaise):
            if stmt.kind not in FAULT_KINDS:
                self._fail("E_SEMA_FAULT", f"unknown fault kind {stmt.kind!r}", stmt)
            return
        if isinstance(stmt, ast.TijaraBlock):
            if stmt.amount is not None:
                self._numeric(self._type_of(stmt.amount), stmt.amount)
            previous = self._enter_scope("tijara")
            saved_frame = self.frame
            for child in stmt.body:
                self._analyze_statement(child)
            self.frame = saved_frame
            self._leave_scope(previous)
            return
        if isinstance(stmt, ast.ExprStmt):
            self._type_of(stmt.value)
            return
        self._fail("E_SEMA_STMT", f"unsupported statement {type(stmt).__name__}", stmt)

    def _analyze_state(self, stmt: ast.StateBind) -> None:
        if stmt.ontology is not None and stmt.ontology not in ONTOLOGIES:
            self._fail("E_SEMA_ONTOLOGY", f"unknown ontology {stmt.ontology!r}", stmt)
        value_type: str | None = None
        if stmt.value is not None:
            value_type = self._type_of(stmt.value)
        type_name = stmt.type_name or value_type or "int"
        if stmt.ontology == "hyle" and stmt.type_name is None:
            type_name = "hyle"
        if stmt.value is not None and stmt.type_name is not None:
            self._compatible(stmt.type_name, value_type or "void", stmt.value)
        if stmt.value is None and stmt.type_name is None:
            type_name = "int"
        if stmt.ontology in {"energeia", "morphe"} and stmt.value is None:
            self._fail(
                "E_SEMA_MORPHE",
                f"{stmt.ontology} state {stmt.name!r} needs an initial value",
                stmt,
            )
        if stmt.ontology == "dynamis" and type_name not in INT_TYPES:
            self._fail("E_SEMA_DYNAMIS", f"dynamis state {stmt.name!r} must be an integer", stmt)
        if stmt.ontology == "hypokeimenon":
            outer = self.scope.parent
            while outer is not None:
                if stmt.name in outer.symbols:
                    self._fail(
                        "E_SEMA_HYPOKEIMENON",
                        f"hypokeimenon {stmt.name!r} shadows an outer state",
                        stmt,
                    )
                outer = outer.parent
        mutable = (
            stmt.mutable
            and stmt.ontology not in IMMUTABLE_ONTOLOGIES
            and not stmt.persistent
        )
        symbol = Symbol(
            stmt.name,
            "state",
            type_name,
            stmt.ontology,
            mutable,
            stmt,
            self.scope.kind,
        )
        self._declare(symbol)

    def _analyze_contract(self, stmt: ast.Muqawala) -> None:
        if stmt.name in self.contracts:
            self._fail("E_SEMA_DUPLICATE", f"duplicate contract {stmt.name!r}", stmt)
        previous = self._enter_scope("muqawala")
        params: dict[str, Symbol] = {}
        for param in stmt.params:
            if param.name in params:
                self._fail("E_SEMA_DUPLICATE", f"duplicate contract parameter {param.name!r}", param)
            type_name = param.type_name or "int"
            if param.ontology == "hyle" and param.type_name is None:
                type_name = "hyle"
            symbol = Symbol(
                param.name,
                "param",
                type_name,
                param.ontology,
                param.ontology != "ananke",
                param,
                self.scope.kind,
            )
            self.scope.symbols[param.name] = symbol
            params[param.name] = symbol
        obligations: list[str] = []
        self.in_contract += 1
        saved_frame = self.frame
        for child in stmt.body:
            if isinstance(child, ast.AletheiaAssert):
                t = self._type_of(child.condition)
                self._numeric(t, child.condition)
                obligations.append("invariant")
                if isinstance(child.condition, ast.BoolLit) and not child.condition.value:
                    self._fail("E_SEMA_ALETHEIA", "contract invariant is statically false", child)
            else:
                self._analyze_statement(child)
        self.frame = saved_frame
        self.in_contract -= 1
        self._leave_scope(previous)
        self.contracts[stmt.name] = ContractState(
            node=stmt,
            params=params,
            return_type=stmt.return_type,
            obligations=tuple(sorted(set(obligations))),
        )
        sink = self.scope.symbols
        if stmt.name not in sink:
            sink[stmt.name] = Symbol(stmt.name, "contract", stmt.return_type, "ethos", False, stmt, self.scope.kind)

    def _analyze_function(self, stmt: ast.Mashru) -> None:
        previous = self._enter_scope("mashru")
        contracts: list[ContractState] = []
        for name in stmt.contracts:
            contract = self.contracts.get(name)
            if contract is None:
                self._fail("E_SEMA_CONTRACT", f"unknown muqawala {name!r}", stmt)
            contracts.append(contract)
        params: dict[str, Symbol] = {}
        return_type: str | None = contracts[0].return_type if contracts else None
        for contract in contracts[1:]:
            if return_type != contract.return_type:
                self._fail("E_SEMA_CONTRACT", "contract return types disagree", stmt)
        for contract in contracts:
            for name, symbol in contract.params.items():
                existing = params.get(name)
                if existing is not None and existing.type_name != symbol.type_name:
                    self._fail("E_SEMA_CONTRACT", f"contract parameter {name!r} disagrees", stmt)
                params[name] = Symbol(
                    symbol.name,
                    "param",
                    symbol.type_name,
                    symbol.ontology,
                    symbol.mutable,
                    symbol.node,
                    self.scope.kind,
                )
        for name, symbol in params.items():
            self.scope.symbols[name] = symbol
        function = FunctionState(
            node=stmt,
            params=params,
            return_type=return_type,
            contracts=tuple(stmt.contracts),
            scope=self.scope,
        )
        self.functions[stmt.name] = function
        container = self.scope.parent
        if container is not None and stmt.name not in container.symbols:
            container.symbols[stmt.name] = Symbol(
                stmt.name, "function", "function", "ethos", False, stmt, container.kind
            )
        old_function = self.current_function
        old_scope = self.scope
        old_frame = self.frame
        self.current_function = function
        for child in stmt.body:
            self._analyze_statement(child)
        if return_type and return_type != "void" and not function.has_return:
            self._fail("E_SEMA_RETURN", f"mashru {stmt.name!r} lacks telos arbah", stmt)
        if function.budget is not None and function.spent is not None and function.spent > function.budget:
            function.scope.budget_known = False
        function.budget = self.scope.budget
        function.spent = self.scope.spent
        self.current_function = old_function
        self.scope = old_scope
        self.frame = old_frame
        self._leave_scope(previous)

    def _analyze_budget(self, stmt: ast.RaasmalDecl) -> None:
        t = self._type_of(stmt.amount)
        self._numeric(t, stmt.amount)
        value: int | None = None
        if isinstance(stmt.amount, ast.IntLit):
            value = stmt.amount.value
            if value < 0:
                self._fail("E_SEMA_BUDGET", "raasmal budget cannot be negative", stmt)
        self.scope.budget = value
        self.scope.budget_known = value is not None
        if self.current_function is not None:
            self.current_function.budget = value
            self.budgets[self.current_function.node.name] = value
        else:
            self.budgets[self.scope.kind] = value

    def _analyze_ledger_op(self, stmt: ast.LedgerOp) -> None:
        symbol = self.scope.lookup(stmt.ledger)
        if symbol is None or symbol.kind != "ledger":
            self._fail("E_SEMA_LEDGER", f"unknown daftar ledger {stmt.ledger!r}", stmt)
        ledger = self.ledgers.get(stmt.ledger)
        if ledger is None:
            self._fail("E_SEMA_LEDGER", f"ledger {stmt.ledger!r} has no declaration", stmt)
        amount: int | None = None
        if stmt.amount is not None:
            t = self._type_of(stmt.amount)
            self._numeric(t, stmt.amount)
            if isinstance(stmt.amount, ast.IntLit):
                amount = stmt.amount.value
            else:
                ledger.dynamic = True
        multiplier = 1
        for limit in self.loop_limits:
            if limit is None:
                multiplier = -1
                break
            multiplier *= limit
        if multiplier < 0:
            ledger.dynamic = True
        if stmt.direction == "istithmar" and stmt.field_name == "debit":
            if amount is not None and multiplier > 0:
                if ledger.debit is not None:
                    ledger.debit += amount * multiplier
                if ledger.live is not None:
                    ledger.live += amount * multiplier
            else:
                ledger.dynamic = True
            if self.scope.budget_known and self.scope.budget is not None and amount is not None and multiplier > 0:
                if self.scope.spent is None:
                    self.scope.spent = 0
                self.scope.spent += amount * multiplier
                if self.scope.spent > self.scope.budget:
                    self.scope.budget_known = False
        elif stmt.direction == "istithmar" and stmt.field_name == "credit":
            if amount is not None and multiplier > 0:
                if ledger.credit is not None:
                    ledger.credit += amount * multiplier
                if ledger.live is not None:
                    ledger.live = max(0, ledger.live - amount * multiplier)
            else:
                ledger.dynamic = True
        elif stmt.direction == "tasfiya":
            if ledger.debit is not None and ledger.credit is not None:
                ledger.credit = ledger.debit
                ledger.live = 0
            else:
                ledger.dynamic = True
        else:
            self._fail("E_SEMA_LEDGER", f"invalid ledger direction {stmt.direction!r}", stmt)
        if ledger.live is not None and ledger.live < 0:
            ledger.live = 0

    def _analyze_control(self, stmt: ast.ControlFlow) -> None:
        if stmt.condition is not None:
            t = self._type_of(stmt.condition, guard=True)
            self._numeric(t, stmt.condition)
        saved_frame = self.frame
        previous = self._enter_scope(stmt.kind)
        for child in stmt.body:
            self._analyze_statement(child)
        self._leave_scope(previous)
        self.frame = saved_frame
        if stmt.orelse is not None:
            previous = self._enter_scope("else")
            for child in stmt.orelse:
                self._analyze_statement(child)
            self._leave_scope(previous)
            self.frame = saved_frame

    def _analyze_loop(self, stmt: ast.ThymosLoop) -> None:
        t = self._type_of(stmt.condition, guard=True)
        self._numeric(t, stmt.condition)
        limit: int | None = None
        if isinstance(stmt.limit, ast.IntLit):
            limit = stmt.limit.value
            if limit <= 0:
                self._fail("E_SEMA_KAIROS", "kairos limit must be positive", stmt.limit)
        else:
            lt = self._type_of(stmt.limit)
            self._numeric(lt, stmt.limit)
        self.loop_limits.append(limit)
        self.in_loop += 1
        saved_frame = self.frame
        previous = self._enter_scope(stmt.kind)
        for child in stmt.body:
            self._analyze_statement(child)
        self._leave_scope(previous)
        self.frame = saved_frame
        self.in_loop -= 1
        self.loop_limits.pop()


def analyze(
    program: ast.Program,
    seed: "Analysis | None" = None,
) -> Analysis:
    analyzer = Analyzer(program)
    if seed is not None:
        for name, fn in seed.functions.items():
            analyzer.functions.setdefault(name, fn)
        for name, ct in seed.contracts.items():
            analyzer.contracts.setdefault(name, ct)
        for name, sym in seed.entry_scope.symbols.items():
            analyzer.entry_scope.symbols.setdefault(name, sym)
        for name, led in seed.ledgers.items():
            analyzer.ledgers.setdefault(name, led)
    return analyzer.analyze()
