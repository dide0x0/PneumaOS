from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .bytecode import BytecodeProgram, CodeObject, compile_bytecode
from .parser import parse
from .sema import Analysis, analyze

MASK64 = (1 << 64) - 1
SIGN64 = 1 << 63
FAULT_KINDS = frozenset({"inqisam", "khasara", "iflas", "aporia"})


class VmFault(Exception):
    def __init__(self, kind: str, message: str, line: int = 0):
        super().__init__(f"{kind}: {message}")
        self.kind = kind
        self.message = message
        self.line = line


class _Return(Exception):
    def __init__(self, value: Any):
        self.value = value


class _Halt(Exception):
    pass


class _HandlerReturn(Exception):
    pass


@dataclass
class Var:
    value: Any
    type_name: str = "int"
    ontology: str | None = None
    mutable: bool = True
    persistent: bool = False


@dataclass
class Ledger:
    name: str
    debit: int = 0
    credit: int = 0
    live: int = 0

    @property
    def balance(self) -> int:
        return self.debit - self.credit


@dataclass
class Env:
    parent: Env | None = None
    vars: dict[str, Var] = field(default_factory=dict)
    ledgers: dict[str, Ledger] = field(default_factory=dict)

    def lookup_var(self, name: str) -> Var | None:
        env: Env | None = self
        while env is not None:
            if name in env.vars:
                return env.vars[name]
            env = env.parent
        return None

    def lookup_ledger(self, name: str) -> Ledger | None:
        env: Env | None = self
        while env is not None:
            if name in env.ledgers:
                return env.ledgers[name]
            env = env.parent
        return None

    def all_ledgers(self) -> list[Ledger]:
        result: dict[str, Ledger] = {}
        env: Env | None = self
        while env is not None:
            for name, ledger in env.ledgers.items():
                result.setdefault(name, ledger)
            env = env.parent
        return [result[name] for name in sorted(result)]


@dataclass
class Budget:
    name: str
    capital: int | None = None
    spent: int = 0


@dataclass
class Kairos:
    name: str
    limit: int
    tick: int = 0


@dataclass
class ExecutionResult:
    status: str
    output: tuple[str, ...]
    value: Any = None
    frame: str = "ego"
    fault_kind: str | None = None
    fault_message: str = ""

    @property
    def stdout(self) -> str:
        return "\n".join(self.output)

    @property
    def ok(self) -> bool:
        return self.status == "ok"


def _same(a: Any, b: Any) -> bool:
    return a == b


class VM:
    def __init__(self, program: BytecodeProgram, analysis: Analysis | None = None):
        self.program = program
        self.analysis = analysis
        self.lines: list[str] = []
        self.frame = "ego"
        self.frame_stack: list[str] = []
        self.env = Env()
        self.budgets: list[Budget] = [Budget("entry")]
        self.loops: list[Kairos] = []
        self.handlers: list[tuple[str, CodeObject]] = []
        self.handler_marks: list[int] = []
        self.value: Any = None
        self.current_function: str = ""
        self.inputs: list[str] = []
        self.input_provider: Callable[[], str] | None = None

    def emit(self, text: str) -> None:
        self.lines.append(text)

    def run(self) -> ExecutionResult:
        try:
            self._exec_code(self.program.entry, self.env)
            try:
                self._validate_ledgers(self.env.all_ledgers(), "entry")
            except VmFault as fault:
                if not self._handle_fault(fault):
                    raise
                self._validate_ledgers(self.env.all_ledgers(), "entry")
            self.emit("nihaya clean")
            return ExecutionResult("ok", tuple(self.lines), self.value, self.frame)
        except VmFault as fault:
            self.emit(f"fault {fault.kind} {fault.message}".rstrip())
            return ExecutionResult(
                "fault",
                tuple(self.lines),
                self.value,
                self.frame,
                fault.kind,
                fault.message,
            )

    def _exec_code(self, code: CodeObject, env: Env) -> Any:
        stack: list[Any] = []
        ip = 0
        instructions = code.instructions
        while ip < len(instructions):
            insn = instructions[ip]
            try:
                result = self._step(insn.op, insn.arg, insn.line, stack, self.env)
            except VmFault as fault:
                if self._handle_fault(fault):
                    ip = self._next_statement_ip(instructions, ip)
                    stack.clear()
                    continue
                raise
            except _Return as ret:
                return ret.value
            except _Halt:
                return self.value
            except _HandlerReturn:
                return None
            if result is None:
                ip += 1
            else:
                ip = result
        return self.value

    @staticmethod
    def _next_statement_ip(instructions: list[Any], ip: int) -> int:
        index = ip + 1
        while index < len(instructions):
            if instructions[index].op == "stmt":
                return index
            index += 1
        return len(instructions)

    def _step(self, op: str, arg: Any, line: int, stack: list[Any], env: Env) -> int | None:
        if op == "stmt":
            return None
        if op == "ritual":
            name, ontology = arg
            self.emit(f"ritual {name} ousia={ontology}")
            return None
        if op == "jump":
            return int(arg)
        if op == "jump_if_false":
            return int(arg) if not stack.pop() else None
        if op == "jump_if_true":
            return int(arg) if stack.pop() else None
        if op == "frame_enter":
            return None
        if op == "frame_push":
            target, kairos = arg
            self.frame_stack.append(self.frame)
            self.frame = target
            suffix = f" kairos={kairos}" if kairos else ""
            self.emit(f"frame {target}{suffix}")
            return None
        if op == "frame_pop":
            if self.frame_stack:
                self.frame = self.frame_stack.pop()
            return None
        if op == "push":
            stack.append(arg)
            return None
        if op == "pop":
            stack.pop()
            return None
        if op == "load":
            var = env.lookup_var(arg)
            if var is None:
                raise VmFault("inqisam", f"unbound state {arg!r}", line)
            stack.append(var.value)
            return None
        if op == "state_decl":
            name, ontology, type_name, mutable, persistent = arg
            value = stack.pop()
            env.vars[name] = Var(value, type_name or "int", ontology, mutable, persistent)
            self.emit(f"state {name}={self._format(value)}")
            return None
        if op == "store":
            name, mode = arg
            value = stack.pop()
            var = env.lookup_var(name)
            if var is None:
                raise VmFault("inqisam", f"unbound state {name!r}", line)
            if not var.mutable or var.ontology == "ananke":
                raise VmFault("inqisam", f"ananke state {name!r} cannot be mutated", line)
            if mode == "~=" and var.ontology != "pathos":
                raise VmFault("inqisam", f"~= requires pathos state, {name!r}", line)
            var.value = value
            return None
        if op == "field_load":
            ledger_name, field_name = arg
            ledger = env.lookup_ledger(ledger_name)
            if ledger is None:
                raise VmFault("inqisam", f"unknown ledger {ledger_name!r}", line)
            if field_name == "debit":
                stack.append(ledger.debit)
            elif field_name == "credit":
                stack.append(ledger.credit)
            elif field_name == "balance":
                stack.append(ledger.balance)
            elif field_name == "live":
                stack.append(ledger.live)
            else:
                raise VmFault("inqisam", f"unknown ledger field {field_name!r}", line)
            return None
        if op == "field_get":
            base = stack.pop()
            raise VmFault("inqisam", "field base is not a daftar value", line)
        if op in {"binop", "unop"}:
            self._operator(op, arg, line, stack)
            return None
        if op == "truth":
            stack.append(1 if stack.pop() else 0)
            return None
        if op == "budget_check":
            amount = stack[-1]
            budget = self.budgets[-1]
            if budget.capital is not None and amount >= 0:
                if budget.spent + amount > budget.capital:
                    raise VmFault("iflas", f"raasmal exceeded in {budget.name}", line)
            return None
        if op == "raasmal":
            amount = stack.pop()
            if amount < 0:
                raise VmFault("iflas", "negative raasmal", line)
            self.budgets[-1].capital = amount
            self.emit(f"raasmal {amount}")
            return None
        if op == "ledger_decl":
            name, ontology = arg
            if env.lookup_ledger(name) is not None:
                raise VmFault("inqisam", f"duplicate ledger {name!r}", line)
            env.ledgers[name] = Ledger(name)
            self.emit(f"daftar {name} opened")
            return None
        if op == "ledger_debit":
            name, field_name = arg
            amount = stack.pop()
            ledger = env.lookup_ledger(name)
            if ledger is None:
                raise VmFault("inqisam", f"unknown ledger {name!r}", line)
            if amount < 0:
                raise VmFault("inqisam", "negative istithmar", line)
            ledger.debit += amount
            ledger.live += amount
            self.budgets[-1].spent += amount
            self.emit(self._ledger_line("istithmar", ledger))
            return None
        if op == "ledger_credit":
            name, settle = arg
            amount = stack.pop()
            ledger = env.lookup_ledger(name)
            if ledger is None:
                raise VmFault("inqisam", f"unknown ledger {name!r}", line)
            if settle:
                ledger.credit += max(0, ledger.debit - ledger.credit)
                ledger.live = 0
            else:
                if amount < 0:
                    raise VmFault("inqisam", "negative tasfiya", line)
                ledger.credit += amount
                ledger.live = max(0, ledger.live - amount)
            self.emit(self._ledger_line("tasfiya", ledger))
            return None
        if op == "company_enter":
            self.emit(f"sharika {arg} enter")
            self.env = Env(parent=self.env)
            self.budgets.append(Budget(str(arg)))
            return None
        if op == "company_exit":
            self._exit_company(arg, line)
            return None
        if op == "function_exit":
            return None
        if op == "tijara_enter":
            amount = stack.pop()
            self.emit(f"tijara amount={self._format(amount)}")
            self.env = Env(parent=self.env)
            return None
        if op == "tijara_exit":
            self.env = self.env.parent or self.env
            return None
        if op == "kairos_begin":
            limit = stack.pop()
            if not isinstance(limit, int) or limit <= 0:
                raise VmFault("inqisam", "kairos limit must be positive", line)
            self.loops.append(Kairos(str(arg), limit))
            return None
        if op == "kairos_check":
            loop = self.loops[-1]
            if loop.tick >= loop.limit:
                if arg.get("strict"):
                    raise VmFault("iflas", f"thymos exhausted at {loop.name}", line)
                return int(arg["target"])
            return None
        if op == "kairos_tick":
            loop = self.loops[-1]
            loop.tick += 1
            self.emit(f"kairos {loop.name} tick {loop.tick}/{loop.limit}")
            return None
        if op == "kairos_end":
            loop = self.loops.pop()
            self.emit(f"kairos {loop.name} settle {loop.tick}/{loop.limit}")
            return None
        if op == "assert_aletheia":
            value = stack.pop()
            if not value:
                raise VmFault("inqisam", "aletheia invariant failed", line)
            return None
        if op == "say":
            value = stack.pop()
            self.emit(f"qal {self._format(value)}")
            return None
        if op == "nomos":
            value = stack.pop()
            if not value:
                raise VmFault("aporia", str(arg) or "nomos law failed", line)
            return None
        if op == "theoria":
            value = stack.pop()
            self.emit(f"theoria {self._format(value)}")
            return None
        if op == "dialogos":
            text = self._dialogos_line(line)
            var = env.lookup_var(str(arg))
            if var is None:
                raise VmFault("inqisam", f"unbound state {arg!r}", line)
            var.value = self._dialogos_value(text, var.type_name)
            self.emit(f"dialogos {arg}={self._format(var.value)}")
            return None
        if op == "ledger_katharsis":
            stack.pop()
            ledger = env.lookup_ledger(str(arg))
            if ledger is None:
                raise VmFault("inqisam", f"unknown ledger {arg!r}", line)
            ledger.credit = ledger.debit
            ledger.live = 0
            self.emit(self._ledger_line("katharsis", ledger))
            return None
        if op == "fault_raise":
            raise VmFault(str(arg), "explicit fault", line)
        if op == "handler_push":
            kind, code = arg
            self.handlers.append((kind, code))
            return None
        if op == "scope_mark":
            self.handler_marks.append(len(self.handlers))
            return None
        if op == "scope_unmark":
            if self.handler_marks:
                depth = self.handler_marks.pop()
                while len(self.handlers) > depth:
                    self.handlers.pop()
            return None
        if op == "handler_return":
            raise _HandlerReturn()
        if op == "call":
            name, arg_names = arg
            values = [stack.pop() for _ in arg_names][::-1]
            result = self._call_function(name, values, arg_names, line)
            stack.append(result)
            return None
        if op == "return":
            value = stack.pop() if stack else 0
            raise _Return(value)
        if op == "result":
            self.value = stack.pop()
            self.emit(f"arbah {self._format(self.value)}")
            return None
        if op == "halt":
            raise _Halt()
        raise VmFault("inqisam", f"unknown opcode {op!r}", line)

    def _dialogos_line(self, line: int) -> str:
        if self.inputs:
            return self.inputs.pop(0)
        if self.input_provider is not None:
            try:
                return str(self.input_provider())
            except Exception as exc:  # noqa: BLE001 - a closed stream is a fault
                raise VmFault("aporia", f"dialogos stream closed: {exc}", line) from exc
        raise VmFault("aporia", "dialogos has no input stream", line)

    @staticmethod
    def _dialogos_value(text: str, type_name: str) -> Any:
        if type_name == "int":
            try:
                return int(text.strip())
            except ValueError as exc:
                raise VmFault("aporia", f"dialogos expects an integer, got {text!r}") from exc
        return text

    def _operator(self, kind: str, arg: Any, line: int, stack: list[Any]) -> None:
        if kind == "unop":
            operand = stack.pop()
            op = arg
            if op == "khaos":
                if self.frame != "id":
                    raise VmFault("inqisam", "khaos dereference outside id", line)
                stack.append(operand)
            elif op == "!":
                stack.append(0 if operand else 1)
            elif op == "-":
                if self.frame == "id":
                    stack.append((-self._unsigned(operand)) & MASK64)
                else:
                    stack.append(-self._signed(operand))
            elif op == "~":
                stack.append((~self._unsigned(operand)) & MASK64)
            else:
                raise VmFault("inqisam", f"unknown unary operator {op!r}", line)
            return
        right = stack.pop()
        left = stack.pop()
        op, guard = arg
        if op in {"&&", "||"}:
            stack.append(1 if (left and right if op == "&&" else left or right) else 0)
            return
        if op == "->":
            stack.append(right)
            return
        if op == "~=":
            stack.append(1 if left == right else 0)
            return
        if op == "==":
            stack.append(1 if _same(left, right) else 0)
            return
        if op == "!=":
            stack.append(1 if not _same(left, right) else 0)
            return
        if not isinstance(left, int) or not isinstance(right, int):
            raise VmFault("inqisam", f"operator {op!r} requires numeric operands", line)
        frame = self.frame
        if frame == "id":
            ua, ub = self._unsigned(left), self._unsigned(right)
            if op == "+":
                result = (ua + ub) & MASK64
            elif op == "-":
                result = (ua - ub) & MASK64
            elif op == "*":
                result = (ua * ub) & MASK64
            elif op == "/":
                if ub == 0:
                    raise VmFault("inqisam", "raw division by zero", line)
                result = ua // ub
            elif op == ">":
                result = 1 if ua > ub else 0
            elif op == "<":
                result = 1 if ua < ub else 0
            elif op == "<=":
                result = 1 if ua <= ub else 0
            elif op == ">=":
                result = 1 if ua >= ub else 0
            else:
                raise VmFault("inqisam", f"unsupported id operator {op!r}", line)
            stack.append(result)
            return
        sa, sb = self._signed(left), self._signed(right)
        if frame == "superego":
            if op == "+":
                stack.append(sa + sb)
                return
            if op == "-":
                result = sa - sb
                budget = self.budgets[-1]
                if result < 0 and budget.capital is not None and -result > budget.capital:
                    raise VmFault("iflas", "negative settlement exceeds raasmal", line)
                stack.append(result)
                return
            if op == "*":
                result = sa * sb
                budget = self.budgets[-1]
                if budget.capital is not None and result > budget.capital:
                    raise VmFault("iflas", "contract scaling exceeds raasmal", line)
                stack.append(result)
                return
            if op == "/":
                if sb == 0 or sa % sb != 0:
                    raise VmFault("inqisam", "inexact superego ratio split", line)
                stack.append(sa // sb)
                return
            if op == ">":
                if guard:
                    stack.append(1 if sa > sb else 0)
                elif sa > sb:
                    stack.append(1)
                else:
                    raise VmFault("iflas", "budget headroom check failed", line)
                return
            if op == "<":
                stack.append(1 if sa < sb else 0)
                return
            if op == "<=":
                stack.append(1 if sa <= sb else 0)
                return
            if op == ">=":
                stack.append(1 if sa >= sb else 0)
                return
            raise VmFault("inqisam", f"unsupported superego operator {op!r}", line)
        if op == "+":
            stack.append(sa + sb)
        elif op == "-":
            stack.append(sa - sb)
        elif op == "*":
            stack.append(sa * sb)
        elif op == "/":
            if sb == 0:
                raise VmFault("inqisam", "signed division by zero", line)
            stack.append(int(sa / sb))
        elif op == ">":
            stack.append(1 if sa > sb else 0)
        elif op == "<":
            stack.append(1 if sa < sb else 0)
        elif op == "<=":
            stack.append(1 if sa <= sb else 0)
        elif op == ">=":
            stack.append(1 if sa >= sb else 0)
        else:
            raise VmFault("inqisam", f"unsupported operator {op!r}", line)

    def _call_function(self, name: str, values: list[Any], arg_names: tuple[str | None, ...], line: int) -> Any:
        code = self.program.functions.get(name)
        if code is None:
            raise VmFault("inqisam", f"unknown mashru {name!r}", line)
        env = Env(parent=self.env)
        slots = list(code.params)
        fill = 0
        for value, arg_name in zip(values, arg_names):
            if arg_name is None:
                while fill < len(slots) and slots[fill] in env.vars:
                    fill += 1
                if fill >= len(slots):
                    raise VmFault("inqisam", f"too many arguments for {name}", line)
                param = slots[fill]
                fill += 1
            else:
                param = arg_name
            if param not in slots:
                raise VmFault("inqisam", f"unknown parameter {param!r} for {name}", line)
            env.vars[param] = Var(value)
        for slot in slots:
            if slot not in env.vars:
                raise VmFault("inqisam", f"missing parameter {slot!r} for {name}", line)
        self._check_contracts(code, env, line)
        saved_env = self.env
        saved_frame = self.frame
        saved_frame_stack = list(self.frame_stack)
        saved_budgets = self.budgets
        saved_handlers = self.handlers
        saved_handler_marks = self.handler_marks
        saved_loops = self.loops
        saved_function = self.current_function
        self.env = env
        self.budgets = [Budget(name)]
        self.handlers = []
        self.handler_marks = []
        self.loops = []
        self.current_function = name
        self.emit(f"mashru {name} enter")
        try:
            result = self._exec_code(code, env)
            try:
                self._validate_ledgers(env.all_ledgers(), f"mashru {name}")
            except VmFault as fault:
                if not self._handle_fault(fault):
                    raise
                self._validate_ledgers(env.all_ledgers(), f"mashru {name}")
            return result
        finally:
            self.emit(f"mashru {name} arbah {self._format(result if 'result' in locals() else 0)}")
            self.env = saved_env
            self.frame = saved_frame
            self.frame_stack = saved_frame_stack
            self.budgets = saved_budgets
            self.handlers = saved_handlers
            self.handler_marks = saved_handler_marks
            self.loops = saved_loops
            self.current_function = saved_function

    def _check_contracts(self, code: CodeObject, env: Env, line: int) -> None:
        for contract_name in code.contracts:
            contract = self.program.contracts.get(contract_name)
            if contract is None:
                continue
            for invariant in contract.invariants:
                saved_env = self.env
                saved_frame = self.frame
                saved_handlers = self.handlers
                saved_handler_marks = self.handler_marks
                saved_loops = self.loops
                saved_budgets = self.budgets
                contract_env = Env()
                for slot in invariant.params:
                    var = env.lookup_var(slot)
                    if var is not None:
                        contract_env.vars[slot] = Var(var.value)
                self.env = contract_env
                self.handlers = []
                self.handler_marks = []
                self.loops = []
                self.budgets = [Budget(f"contract:{contract_name}")]
                try:
                    value = self._exec_code(invariant, contract_env)
                finally:
                    self.env = saved_env
                    self.frame = saved_frame
                    self.handlers = saved_handlers
                    self.handler_marks = saved_handler_marks
                    self.loops = saved_loops
                    self.budgets = saved_budgets
                if not value:
                    raise VmFault("inqisam", f"muqawala {contract_name} invariant failed", line)

    def _exit_company(self, name: str, line: int) -> None:
        while True:
            try:
                self._validate_ledgers(list(self.env.ledgers.values()), f"sharika {name}")
                break
            except VmFault as fault:
                if not self._handle_fault(fault):
                    raise
        ledgers = [self.env.ledgers[key] for key in sorted(self.env.ledgers)]
        summary = ", ".join(
            f"{ledger.name}:{ledger.debit}/{ledger.credit}/{ledger.live}" for ledger in ledgers
        )
        self.emit(f"sharika {name} seal {summary or 'void'}")
        if self.env.parent is not None:
            self.env = self.env.parent
        if len(self.budgets) > 1:
            self.budgets.pop()

    def _validate_ledgers(self, ledgers: list[Ledger], where: str) -> None:
        for ledger in ledgers:
            if ledger.debit != ledger.credit:
                raise VmFault(
                    "iflas",
                    f"unbalanced daftar {ledger.name} at {where}: {ledger.debit}!={ledger.credit}",
                )
            if ledger.live != 0:
                raise VmFault("iflas", f"live istithmar remains in {ledger.name} at {where}", 0)

    def _handle_fault(self, fault: VmFault) -> bool:
        index = -1
        for position in range(len(self.handlers) - 1, -1, -1):
            kind, _ = self.handlers[position]
            if kind == fault.kind or kind == "*":
                index = position
                break
        if index < 0:
            return False
        kind, code = self.handlers.pop(index)
        self.emit(f"khatar {fault.kind} caught")
        saved_frame = self.frame
        saved_stack = list(self.frame_stack)
        saved_marks = self.handler_marks
        self.handler_marks = []
        try:
            self._exec_code(code, self.env)
        except _HandlerReturn:
            pass
        finally:
            self.frame = saved_frame
            self.frame_stack = saved_stack
            self.handler_marks = saved_marks
        return True

    def _ledger_line(self, operation: str, ledger: Ledger) -> str:
        return (
            f"ledger {ledger.name} {operation} debit={ledger.debit} "
            f"credit={ledger.credit} live={ledger.live}"
        )

    @staticmethod
    def _format(value: Any) -> str:
        if isinstance(value, str):
            return value
        if value is True:
            return "sahih"
        if value is False:
            return "batil"
        return str(value)

    @staticmethod
    def _unsigned(value: int) -> int:
        return int(value) & MASK64

    @staticmethod
    def _signed(value: int) -> int:
        raw = int(value) & MASK64
        return raw - (1 << 64) if raw & SIGN64 else raw

    def merge_program(self, program: BytecodeProgram) -> None:
        for name, code in program.functions.items():
            self.program.functions.setdefault(name, code)
        for name, contract in program.contracts.items():
            self.program.contracts.setdefault(name, contract)

    def execute_code(self, code: CodeObject) -> ExecutionResult:
        self.lines = []
        try:
            self._exec_code(code, self.env)
            self._validate_ledgers(self.env.all_ledgers(), "entry")
            self.emit("nihaya clean")
            return ExecutionResult("ok", tuple(self.lines), self.value, self.frame)
        except VmFault as fault:
            self.emit(f"fault {fault.kind} {fault.message}".rstrip())
            return ExecutionResult(
                "fault",
                tuple(self.lines),
                self.value,
                self.frame,
                fault.kind,
                fault.message,
            )

    def call_mashru(self, name: str, args: list[Any]) -> Any:
        code = self.program.functions.get(name)
        if code is None:
            raise VmFault("inqisam", f"unknown mashru {name!r}", 0)
        arg_names = tuple([None] * len(args))
        return self._call_function(name, args, arg_names, 0)


def run_bytecode(program: BytecodeProgram, analysis: Analysis | None = None) -> ExecutionResult:
    return VM(program, analysis).run()


def run_source(source: str, filename: str = "<nafs>") -> ExecutionResult:
    tree = parse(source, filename)
    analysis = analyze(tree)
    return run_bytecode(compile_bytecode(analysis), analysis)
