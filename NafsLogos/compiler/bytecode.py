from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

from . import ast_nodes as ast
from .sema import Analysis


@dataclass(frozen=True)
class Instruction:
    op: str
    arg: Any = None
    line: int = 0


@dataclass
class CodeObject:
    name: str
    params: tuple[str, ...]
    return_type: str
    instructions: list[Instruction]
    kind: str = "function"
    contracts: tuple[str, ...] = ()


@dataclass(frozen=True)
class ParamSpec:
    name: str
    type_name: str
    ontology: str | None


@dataclass
class ContractCode:
    name: str
    params: tuple[ParamSpec, ...]
    return_type: str
    invariants: tuple[CodeObject, ...]


@dataclass
class BytecodeProgram:
    name: str
    entry: CodeObject
    functions: dict[str, CodeObject]
    contracts: dict[str, ContractCode]
    source: str = ""

    @property
    def opcodes(self) -> tuple[str, ...]:
        found: set[str] = set()

        def visit(code: CodeObject) -> None:
            for insn in code.instructions:
                found.add(insn.op)
                if insn.op == "handler_push":
                    visit(insn.arg[1])

        visit(self.entry)
        for code in self.functions.values():
            visit(code)
        for contract in self.contracts.values():
            for code in contract.invariants:
                visit(code)
        return tuple(sorted(found))

    def all_code(self) -> tuple[CodeObject, ...]:
        codes = [self.entry, *self.functions.values()]
        for contract in self.contracts.values():
            codes.extend(contract.invariants)
        return tuple(codes)

    def disassemble(self) -> str:
        lines: list[str] = []
        for code in self.all_code():
            lines.append(f"code {code.kind}:{code.name} params={','.join(code.params)}")
            for index, insn in enumerate(code.instructions):
                lines.append(f"{index:04d} {insn.op} {insn.arg!r}")
        return "\n".join(lines)


class CodeBuilder:
    def __init__(self, name: str):
        self.name = name
        self.instructions: list[Instruction] = []
        self.labels: dict[str, int] = {}
        self.patches: list[tuple[int, str]] = []

    def emit(self, op: str, arg: Any = None, line: int = 0) -> int:
        index = len(self.instructions)
        self.instructions.append(Instruction(op, arg, line))
        return index

    def label(self, name: str) -> int:
        if name in self.labels:
            raise ValueError(f"duplicate label {name}")
        self.labels[name] = len(self.instructions)
        return self.labels[name]

    def jump(self, op: str, label: str, line: int = 0, extra: Any = None) -> int:
        index = self.emit(op, extra, line)
        self.patches.append((index, label))
        return index

    def finish(self) -> list[Instruction]:
        for index, label in self.patches:
            if label not in self.labels:
                raise ValueError(f"undefined label {label}")
            insn = self.instructions[index]
            target = self.labels[label]
            if insn.op in {"jump", "jump_if_false", "jump_if_true"}:
                self.instructions[index] = Instruction(insn.op, target, insn.line)
            elif insn.op == "kairos_check":
                arg = dict(insn.arg)
                arg["target"] = target
                self.instructions[index] = Instruction(insn.op, arg, insn.line)
        return self.instructions


class Compiler:
    def __init__(self, analysis: Analysis):
        self.analysis = analysis
        self.builder = CodeBuilder("entry")
        self.frame_depth = 0
        self._labels = 0
        self._function_code: dict[str, CodeObject] = {}
        self._contract_code: dict[str, ContractCode] = {}
        self._active_function: ast.Mashru | None = None
        self._compiling_functions: set[str] = set()

    def _next_label(self, prefix: str) -> str:
        self._labels += 1
        return f"{prefix}_{self._labels}"

    def compile(self) -> BytecodeProgram:
        for name in self.analysis.contracts:
            self._compile_contract(name)
        function_names = list(self.analysis.functions)
        for name in function_names:
            self._compile_function(name)
        entry = self.analysis.program.entry
        self.builder = CodeBuilder("entry")
        self.frame_depth = 0
        self.builder.emit("ritual", (entry.name, entry.ontology), entry.line)
        self._compile_block(entry.body, 0)
        self.builder.emit("halt", None, entry.line)
        entry_code = CodeObject(
            name="entry",
            params=(),
            return_type="void",
            instructions=self.builder.finish(),
            kind="entry",
        )
        return BytecodeProgram(
            name=entry.name,
            entry=entry_code,
            functions=dict(sorted(self._function_code.items())),
            contracts=dict(sorted(self._contract_code.items())),
            source=self.analysis.program.source,
        )

    def _compile_contract(self, name: str) -> None:
        if name in self._contract_code:
            return
        contract = self.analysis.contracts[name]
        invariants: list[CodeObject] = []
        for index, stmt in enumerate(contract.node.body):
            if not isinstance(stmt, ast.AletheiaAssert):
                continue
            saved = self.builder
            self.builder = CodeBuilder(f"contract:{name}:{index}")
            self._compile_expr(stmt.condition)
            self.builder.emit("return", None, stmt.line)
            code = CodeObject(
                name=f"contract:{name}:{index}",
                params=tuple(contract.params),
                return_type="bool",
                instructions=self.builder.finish(),
                kind="contract",
            )
            invariants.append(code)
            self.builder = saved
        self._contract_code[name] = ContractCode(
            name=name,
            params=tuple(
                ParamSpec(param.name, param.type_name or "int", param.ontology)
                for param in contract.node.params
            ),
            return_type=contract.return_type,
            invariants=tuple(invariants),
        )

    def _compile_function(self, name: str) -> None:
        if name in self._function_code or name in self._compiling_functions:
            return
        function = self.analysis.functions.get(name)
        if function is None:
            return
        self._compiling_functions.add(name)
        saved_builder = self.builder
        saved_depth = self.frame_depth
        saved_active = self._active_function
        self.builder = CodeBuilder(name)
        self.frame_depth = 0
        self._active_function = function.node
        self.builder.emit("frame_enter", name, function.node.line)
        self._compile_block(function.node.body, 0)
        self.builder.emit("function_exit", name, function.node.line)
        self.builder.emit("push", 0, function.node.line)
        self.builder.emit("return", None, function.node.line)
        code = CodeObject(
            name=name,
            params=tuple(function.params),
            return_type=function.return_type or "void",
            instructions=self.builder.finish(),
            kind="function",
            contracts=function.contracts,
        )
        self._function_code[name] = code
        self._active_function = saved_active
        self.frame_depth = saved_depth
        self.builder = saved_builder
        self._compiling_functions.discard(name)

    def _compile_block(self, statements: Iterable[ast.Stmt], base_depth: int) -> None:
        self.builder.emit("scope_mark", None)
        for stmt in statements:
            self.builder.emit("stmt", None, stmt.line)
            self._compile_stmt(stmt)
        self.builder.emit("scope_unmark", None)
        while self.frame_depth > base_depth:
            self.builder.emit("frame_pop", None)
            self.frame_depth -= 1

    def _compile_stmt(self, stmt: ast.Stmt) -> None:
        if isinstance(stmt, ast.FrameShift):
            target = stmt.target
            self.builder.emit("frame_push", (target, self._constant_text(stmt.kairos)), stmt.line)
            self.frame_depth += 1
            return
        if isinstance(stmt, ast.StateBind):
            if stmt.value is None:
                self.builder.emit("push", 0, stmt.line)
            else:
                self._compile_expr(stmt.value)
            self.builder.emit(
                "state_decl",
                (stmt.name, stmt.ontology, stmt.type_name, stmt.mutable, stmt.persistent),
                stmt.line,
            )
            return
        if isinstance(stmt, ast.DaftarDecl):
            self.builder.emit("ledger_decl", (stmt.name, stmt.ontology), stmt.line)
            saved = self.frame_depth
            self._compile_block(stmt.body, saved)
            return
        if isinstance(stmt, ast.LedgerOp):
            if stmt.direction == "istithmar" and stmt.field_name == "debit":
                assert stmt.amount is not None
                self._compile_expr(stmt.amount)
                self.builder.emit("budget_check", stmt.ledger, stmt.line)
                self.builder.emit("ledger_debit", (stmt.ledger, stmt.field_name), stmt.line)
            elif stmt.direction == "istithmar":
                if stmt.amount is None:
                    self.builder.emit("push", 0, stmt.line)
                else:
                    self._compile_expr(stmt.amount)
                self.builder.emit("ledger_credit", (stmt.ledger, False), stmt.line)
            else:
                self.builder.emit("push", 0, stmt.line)
                self.builder.emit("ledger_credit", (stmt.ledger, True), stmt.line)
            return
        if isinstance(stmt, ast.RaasmalDecl):
            self._compile_expr(stmt.amount)
            self.builder.emit("raasmal", None, stmt.line)
            return
        if isinstance(stmt, ast.Sharika):
            self.builder.emit("company_enter", stmt.name, stmt.line)
            saved = self.frame_depth
            self._compile_block(stmt.body, saved)
            self.builder.emit("company_exit", stmt.name, stmt.line)
            return
        if isinstance(stmt, ast.Muqawala):
            return
        if isinstance(stmt, ast.Mashru):
            if stmt.name not in self._function_code:
                self._compile_function(stmt.name)
            return
        if isinstance(stmt, ast.ControlFlow):
            self._compile_control(stmt)
            return
        if isinstance(stmt, ast.ThymosLoop):
            self._compile_loop(stmt)
            return
        if isinstance(stmt, ast.KhatarBlock):
            saved_builder = self.builder
            saved_depth = self.frame_depth
            self.builder = CodeBuilder(f"handler_{stmt.line}_{stmt.col}")
            self.frame_depth = 0
            self._compile_block(stmt.body, 0)
            self.builder.emit("handler_return", None, stmt.line)
            handler_code = CodeObject(
                name=self.builder.name,
                params=(),
                return_type="void",
                instructions=self.builder.finish(),
                kind="handler",
            )
            self.builder = saved_builder
            self.frame_depth = saved_depth
            self.builder.emit("handler_push", (stmt.fault_kind or "*", handler_code), stmt.line)
            return
        if isinstance(stmt, ast.TelosArbah):
            self._compile_expr(stmt.value)
            if self._active_function is not None:
                self.builder.emit("return", None, stmt.line)
            else:
                self.builder.emit("result", None, stmt.line)
            return
        if isinstance(stmt, ast.AletheiaAssert):
            self._compile_expr(stmt.condition)
            self.builder.emit("assert_aletheia", None, stmt.line)
            return
        if isinstance(stmt, ast.Assignment):
            self._compile_expr(stmt.value)
            self.builder.emit("store", (stmt.target, stmt.op), stmt.line)
            return
        if isinstance(stmt, ast.Say):
            for value in stmt.values:
                self._compile_expr(value)
                self.builder.emit("say", None, stmt.line)
            return
        if isinstance(stmt, ast.NomosLaw):
            self._compile_expr(stmt.condition, guard=True)
            self.builder.emit("nomos", stmt.message, stmt.line)
            return
        if isinstance(stmt, ast.TheoriaTrace):
            for value in stmt.values:
                self._compile_expr(value)
                self.builder.emit("theoria", None, stmt.line)
            return
        if isinstance(stmt, ast.DialogosRead):
            self.builder.emit("dialogos", stmt.target, stmt.line)
            return
        if isinstance(stmt, ast.Katharsis):
            self.builder.emit("push", 0, stmt.line)
            self.builder.emit("ledger_katharsis", stmt.ledger, stmt.line)
            return
        if isinstance(stmt, ast.Syllogismos):
            end_label = self._next_label("syllog_end")
            for branch in stmt.branches:
                next_label = self._next_label("syllog_next")
                self._compile_expr(branch.condition, guard=True)
                self.builder.jump("jump_if_false", next_label, branch.line)
                saved = self.frame_depth
                self._compile_block(branch.body, saved)
                self.frame_depth = saved
                self.builder.jump("jump", end_label, branch.line)
                self.builder.label(next_label)
            saved = self.frame_depth
            if stmt.orelse is not None:
                self._compile_block(stmt.orelse, saved)
            self.frame_depth = saved
            self.builder.label(end_label)
            return
        if isinstance(stmt, ast.FaultRaise):
            self.builder.emit("fault_raise", stmt.kind, stmt.line)
            return
        if isinstance(stmt, ast.TijaraBlock):
            if stmt.amount is not None:
                self._compile_expr(stmt.amount)
            else:
                self.builder.emit("push", 0, stmt.line)
            self.builder.emit("tijara_enter", None, stmt.line)
            saved = self.frame_depth
            self._compile_block(stmt.body, saved)
            self.builder.emit("tijara_exit", None, stmt.line)
            return
        if isinstance(stmt, ast.ExprStmt):
            self._compile_expr(stmt.value)
            self.builder.emit("pop", None, stmt.line)
            return
        raise ValueError(f"cannot compile {type(stmt).__name__}")

    def _compile_control(self, stmt: ast.ControlFlow) -> None:
        if stmt.kind == "iza_kan" and stmt.condition is not None:
            else_label = self._next_label("else")
            end_label = self._next_label("endif")
            self._compile_expr(stmt.condition, guard=True)
            self.builder.jump("jump_if_false", else_label, stmt.line)
            saved = self.frame_depth
            self._compile_block(stmt.body, saved)
            self.frame_depth = saved
            self.builder.jump("jump", end_label, stmt.line)
            self.builder.label(else_label)
            saved = self.frame_depth
            if stmt.orelse is not None:
                self._compile_block(stmt.orelse, saved)
            self.frame_depth = saved
            self.builder.label(end_label)
            return
        saved = self.frame_depth
        self._compile_block(stmt.body, saved)
        if stmt.orelse is not None:
            self._compile_block(stmt.orelse, saved)
        self.frame_depth = saved

    def _compile_loop(self, stmt: ast.ThymosLoop) -> None:
        start = self._next_label("loop")
        end = self._next_label("loop_end")
        loop_name = f"{stmt.kind}:{stmt.line}"
        self._compile_expr(stmt.limit)
        self.builder.emit("kairos_begin", loop_name, stmt.line)
        self.builder.label(start)
        self.builder.jump(
            "kairos_check",
            end,
            stmt.line,
            {"strict": stmt.kind == "thymos", "name": loop_name, "target": 0},
        )
        self._compile_expr(stmt.condition, guard=True)
        self.builder.jump("jump_if_false", end, stmt.line)
        saved = self.frame_depth
        self._compile_block(stmt.body, saved)
        self.frame_depth = saved
        self.builder.emit("kairos_tick", loop_name, stmt.line)
        self.builder.jump("jump", start, stmt.line)
        self.builder.label(end)
        self.builder.emit("kairos_end", loop_name, stmt.line)

    def _compile_expr(self, expr: ast.Expr, guard: bool = False) -> None:
        if isinstance(expr, ast.IntLit):
            self.builder.emit("push", expr.value, expr.line)
            return
        if isinstance(expr, ast.BoolLit):
            self.builder.emit("push", 1 if expr.value else 0, expr.line)
            return
        if isinstance(expr, ast.StringLit):
            self.builder.emit("push", expr.value, expr.line)
            return
        if isinstance(expr, ast.Name):
            if expr.value == "ananke":
                self.builder.emit("push", 1, expr.line)
            else:
                self.builder.emit("load", expr.value, expr.line)
            return
        if isinstance(expr, ast.FieldAccess):
            if isinstance(expr.base, ast.Name):
                self.builder.emit("field_load", (expr.base.value, expr.field_name), expr.line)
            else:
                self._compile_expr(expr.base)
                self.builder.emit("field_get", expr.field_name, expr.line)
            return
        if isinstance(expr, ast.UnaryExpr):
            self._compile_expr(expr.operand)
            self.builder.emit("unop", expr.op, expr.line)
            return
        if isinstance(expr, ast.BinaryExpr):
            self._compile_expr(expr.left, guard)
            self._compile_expr(expr.right, guard)
            self.builder.emit("binop", (expr.op, guard), expr.line)
            return
        if isinstance(expr, ast.Call):
            callee = expr.callee
            if callee == "logos":
                self._compile_expr(expr.args[0].value, guard)
                self.builder.emit("truth", None, expr.line)
                return
            if callee in {"chronos", "entelecheia"}:
                self._compile_expr(expr.args[0].value, guard)
                return
            if callee not in self.analysis.functions:
                raise ValueError(f"unknown callable {callee}")
            if callee not in self._function_code:
                self._compile_function(callee)
            for arg in expr.args:
                self._compile_expr(arg.value, guard)
            self.builder.emit(
                "call",
                (callee, tuple(arg.name for arg in expr.args)),
                expr.line,
            )
            return
        raise ValueError(f"cannot compile expression {type(expr).__name__}")

    def _constant_text(self, expr: ast.Expr | None) -> str:
        if expr is None:
            return ""
        if isinstance(expr, ast.Name):
            return expr.value
        if isinstance(expr, ast.IntLit):
            return str(expr.value)
        if isinstance(expr, ast.StringLit):
            return expr.value
        return "dynamic"


def compile_bytecode(analysis: Analysis) -> BytecodeProgram:
    return Compiler(analysis).compile()
