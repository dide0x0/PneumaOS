from __future__ import annotations

import re
from dataclasses import dataclass

from . import ast_nodes as ast
from .sema import Analysis

C_KEYWORDS = frozenset(
    {
        "auto", "break", "case", "char", "const", "continue", "default", "do",
        "double", "else", "enum", "extern", "float", "for", "goto", "if",
        "inline", "int", "long", "register", "restrict", "return", "short",
        "signed", "sizeof", "static", "struct", "switch", "typedef", "union",
        "unsigned", "void", "volatile", "while", "u8", "i64", "u64",
    }
)


class CodegenError(Exception):
    pass


def _ident(text: str) -> str:
    value = re.sub(r"[^A-Za-z0-9_]", "_", text)
    if not value or value[0].isdigit():
        value = "_" + value
    if value in C_KEYWORDS:
        value = "nafs_" + value
    return value


def _c_string(value: str) -> str:
    parts = ['"']
    for ch in value:
        if ch == "\\":
            parts.append("\\\\")
        elif ch == '"':
            parts.append('\\"')
        elif ch == "\n":
            parts.append("\\n")
        elif ch == "\t":
            parts.append("\\t")
        elif ch == "\r":
            parts.append("\\r")
        elif 32 <= ord(ch) < 127:
            parts.append(ch)
        else:
            parts.append("?")
    parts.append('"')
    return "".join(parts)


RUNTIME = r"""
typedef unsigned char nafs_u8;
typedef signed char nafs_i8;
typedef unsigned short nafs_u16;
typedef signed short nafs_i16;
typedef unsigned int nafs_u32;
typedef signed int nafs_i32;
typedef unsigned long long nafs_u64;
typedef signed long long nafs_i64;

typedef void (*NafsSink)(const char *text, nafs_u64 length);

typedef enum {
    NAFS_FRAME_ID = 0,
    NAFS_FRAME_EGO = 1,
    NAFS_FRAME_SUPEREGO = 2
} NafsFrame;

typedef enum {
    NAFS_OK = 0,
    NAFS_INQISAM = 1,
    NAFS_KHASARA = 2,
    NAFS_IFLAS = 3,
    NAFS_APORIA = 4
} NafsFaultCode;

typedef struct {
    NafsFaultCode code;
    const char *message;
    nafs_u64 line;
} NafsFault;

typedef struct {
    NafsFrame frame;
    NafsFrame frame_stack[64];
    nafs_u64 frame_depth;
    nafs_u64 budget;
    nafs_u64 spent;
    int budget_set;
} NafsFrameState;

typedef struct {
    nafs_u64 debit;
    nafs_u64 credit;
    nafs_u64 live;
} NafsLedger;

static NafsSink nafs_sink;
static NafsFrameState nafs_runtime;

static void nafs_fault_set(NafsFault *fault, NafsFaultCode code, const char *message, nafs_u64 line) {
    if (fault->code == NAFS_OK) {
        fault->code = code;
        fault->message = message;
        fault->line = line;
    }
}

static void nafs_emit(const char *text, nafs_u64 length) {
    if (nafs_sink != 0) {
        nafs_sink(text, length);
    }
}

static void nafs_text(const char *text) {
    nafs_u64 length = 0;
    while (text[length] != 0) {
        length++;
    }
    nafs_emit(text, length);
}

static void nafs_say_i64(nafs_i64 value) {
    char buffer[32];
    nafs_u64 magnitude;
    int index = 31;
    int negative = 0;
    buffer[index] = 0;
    if (value < 0 && nafs_runtime.frame == NAFS_FRAME_ID) {
        magnitude = (nafs_u64)value;
    } else if (value < 0) {
        magnitude = (nafs_u64)(-(value + 1)) + 1;
        negative = 1;
    } else {
        magnitude = (nafs_u64)value;
    }
    if (magnitude == 0) {
        buffer[--index] = '0';
    } else {
        while (magnitude != 0) {
            buffer[--index] = (char)('0' + (magnitude % 10));
            magnitude /= 10;
        }
    }
    if (negative != 0) {
        buffer[--index] = '-';
    }
    {
        nafs_u64 length = 0;
        while (buffer[index + (int)length] != 0) {
            length++;
        }
        nafs_emit(buffer + index, length);
    }
}

static void nafs_frame_switch(NafsFrameState *state, NafsFrame frame) {
    if (state->frame_depth < 64) {
        state->frame_stack[state->frame_depth] = state->frame;
        state->frame_depth++;
    }
    state->frame = frame;
}

static void nafs_frame_pop(NafsFrameState *state) {
    if (state->frame_depth > 0) {
        state->frame_depth--;
        state->frame = state->frame_stack[state->frame_depth];
    }
}

static void nafs_budget_reset(NafsFrameState *state) {
    state->budget = 0;
    state->spent = 0;
    state->budget_set = 0;
}

static void nafs_budget_set(NafsFrameState *state, nafs_u64 amount) {
    state->budget = amount;
    state->spent = 0;
    state->budget_set = 1;
}

static int nafs_budget_check(NafsFrameState *state, nafs_u64 amount, NafsFault *fault) {
    if (state->budget_set != 0 && state->spent + amount > state->budget) {
        nafs_fault_set(fault, NAFS_IFLAS, "raasmal exceeded", 0);
        return 0;
    }
    return 1;
}

static int nafs_ledger_debit(NafsLedger *ledger, nafs_i64 amount, NafsFault *fault) {
    if (amount < 0) {
        nafs_fault_set(fault, NAFS_INQISAM, "negative istithmar", 0);
        return 0;
    }
    if (!nafs_budget_check(&nafs_runtime, (nafs_u64)amount, fault)) {
        return 0;
    }
    ledger->debit += (nafs_u64)amount;
    ledger->live += (nafs_u64)amount;
    nafs_runtime.spent += (nafs_u64)amount;
    return 1;
}

static void nafs_ledger_credit(NafsLedger *ledger, nafs_i64 amount, int settle, NafsFault *fault) {
    if (settle != 0) {
        if (ledger->debit > ledger->credit) {
            ledger->credit = ledger->debit;
        }
        ledger->live = 0;
    } else {
        if (amount < 0) {
            nafs_fault_set(fault, NAFS_INQISAM, "negative tasfiya", 0);
            return;
        }
        ledger->credit += (nafs_u64)amount;
        ledger->live = ledger->live > (nafs_u64)amount ? ledger->live - (nafs_u64)amount : 0;
    }
}

static int nafs_ledger_seal(NafsLedger *ledger, NafsFault *fault) {
    if (ledger->debit != ledger->credit) {
        nafs_fault_set(fault, NAFS_IFLAS, "unbalanced daftar", 0);
        return 0;
    }
    if (ledger->live != 0) {
        nafs_fault_set(fault, NAFS_IFLAS, "live istithmar remains", 0);
        return 0;
    }
    return 1;
}

static nafs_i64 nafs_add(nafs_i64 left, nafs_i64 right, NafsFault *fault) {
    (void)fault;
    if (nafs_runtime.frame == NAFS_FRAME_ID) {
        return (nafs_i64)((nafs_u64)left + (nafs_u64)right);
    }
    return left + right;
}

static nafs_i64 nafs_sub(nafs_i64 left, nafs_i64 right, NafsFault *fault) {
    if (nafs_runtime.frame == NAFS_FRAME_ID) {
        return (nafs_i64)((nafs_u64)left - (nafs_u64)right);
    }
    if (nafs_runtime.frame == NAFS_FRAME_SUPEREGO) {
        nafs_i64 result = left - right;
        if (result < 0 && nafs_runtime.budget_set != 0 && (nafs_u64)(-(result + 1)) + 1 > nafs_runtime.budget) {
            nafs_fault_set(fault, NAFS_IFLAS, "negative settlement exceeds raasmal", 0);
        }
        return result;
    }
    return left - right;
}

static nafs_i64 nafs_mul(nafs_i64 left, nafs_i64 right, NafsFault *fault) {
    if (nafs_runtime.frame == NAFS_FRAME_ID) {
        return (nafs_i64)((nafs_u64)left * (nafs_u64)right);
    }
    if (nafs_runtime.frame == NAFS_FRAME_SUPEREGO) {
        nafs_i64 result = left * right;
        if (nafs_runtime.budget_set != 0 && result > (nafs_i64)nafs_runtime.budget) {
            nafs_fault_set(fault, NAFS_IFLAS, "contract scaling exceeds raasmal", 0);
        }
        return result;
    }
    return left * right;
}

static nafs_i64 nafs_div(nafs_i64 left, nafs_i64 right, NafsFault *fault) {
    if (nafs_runtime.frame == NAFS_FRAME_ID) {
        if ((nafs_u64)right == 0) {
            nafs_fault_set(fault, NAFS_INQISAM, "raw division by zero", 0);
            return 0;
        }
        return (nafs_i64)((nafs_u64)left / (nafs_u64)right);
    }
    if (nafs_runtime.frame == NAFS_FRAME_SUPEREGO) {
        if (right == 0 || left % right != 0) {
            nafs_fault_set(fault, NAFS_INQISAM, "inexact superego ratio split", 0);
            return 0;
        }
        return left / right;
    }
    if (right == 0) {
        nafs_fault_set(fault, NAFS_INQISAM, "signed division by zero", 0);
        return 0;
    }
    return left / right;
}

static nafs_i64 nafs_gt(nafs_i64 left, nafs_i64 right, NafsFault *fault) {
    if (nafs_runtime.frame == NAFS_FRAME_ID) {
        return (nafs_u64)left > (nafs_u64)right;
    }
    if (nafs_runtime.frame == NAFS_FRAME_SUPEREGO && left <= right) {
        nafs_fault_set(fault, NAFS_IFLAS, "budget headroom check failed", 0);
        return 0;
    }
    return left > right;
}

static nafs_i64 nafs_guard_gt(nafs_i64 left, nafs_i64 right, NafsFault *fault) {
    (void)fault;
    if (nafs_runtime.frame == NAFS_FRAME_ID) {
        return (nafs_u64)left > (nafs_u64)right;
    }
    return left > right;
}

static nafs_i64 nafs_lt(nafs_i64 left, nafs_i64 right, NafsFault *fault) {
    (void)fault;
    if (nafs_runtime.frame == NAFS_FRAME_ID) {
        return (nafs_u64)left < (nafs_u64)right;
    }
    return left < right;
}

static nafs_i64 nafs_le(nafs_i64 left, nafs_i64 right, NafsFault *fault) {
    (void)fault;
    if (nafs_runtime.frame == NAFS_FRAME_ID) {
        return (nafs_u64)left <= (nafs_u64)right;
    }
    return left <= right;
}

static nafs_i64 nafs_ge(nafs_i64 left, nafs_i64 right, NafsFault *fault) {
    (void)fault;
    if (nafs_runtime.frame == NAFS_FRAME_ID) {
        return (nafs_u64)left >= (nafs_u64)right;
    }
    return left >= right;
}

static nafs_i64 nafs_eq(nafs_i64 left, nafs_i64 right, NafsFault *fault) {
    (void)fault;
    return left == right;
}

static nafs_i64 nafs_ne(nafs_i64 left, nafs_i64 right, NafsFault *fault) {
    (void)fault;
    return left != right;
}

static nafs_i64 nafs_neg(nafs_i64 value, NafsFault *fault) {
    (void)fault;
    if (nafs_runtime.frame == NAFS_FRAME_ID) {
        return (nafs_i64)(0 - (nafs_u64)value);
    }
    return -value;
}

static nafs_i64 nafs_khaos(nafs_i64 value, NafsFault *fault) {
    if (nafs_runtime.frame != NAFS_FRAME_ID) {
        nafs_fault_set(fault, NAFS_INQISAM, "khaos dereference outside id", 0);
        return 0;
    }
    return value;
}

static int nafs_check(NafsFault *fault) {
    return fault->code == NAFS_OK;
}

static void nafs_khatar_caught(NafsFault *fault) {
    nafs_text("khatar ");
    if (fault->code == NAFS_INQISAM) {
        nafs_text("inqisam");
    } else if (fault->code == NAFS_KHASARA) {
        nafs_text("khasara");
    } else if (fault->code == NAFS_IFLAS) {
        nafs_text("iflas");
    } else if (fault->code == NAFS_APORIA) {
        nafs_text("aporia");
    }
    nafs_text(" caught\n");
}

static void nafs_fault_emit(NafsFault *fault) {
    if (fault->code == NAFS_INQISAM) {
        nafs_text("fault inqisam ");
    } else if (fault->code == NAFS_KHASARA) {
        nafs_text("fault khasara ");
    } else if (fault->code == NAFS_IFLAS) {
        nafs_text("fault iflas ");
    } else if (fault->code == NAFS_APORIA) {
        nafs_text("fault aporia ");
    }
    if (fault->message != 0) {
        nafs_text(fault->message);
    }
    nafs_text("\n");
}
"""


@dataclass
class HandlerCode:
    kind: str | None
    code: str
    label: str
    active: str


@dataclass
class FunctionSignature:
    name: str
    params: list[str]
    c_params: list[str]
    return_type: str


class CGenerator:
    def __init__(self, analysis: Analysis):
        self.analysis = analysis
        self.parts: list[str] = [RUNTIME]
        self.scopes: list[dict[str, str]] = [{}]
        self.global_vars: dict[str, str] = {}
        self.var_names: dict[int, str] = {}
        self.ledger_names: dict[int, str] = {}
        self.ledger_name_map: dict[str, str] = {}
        self.handler_names: dict[int, str] = {}
        self.handler_labels: dict[int, str] = {}
        self.global_ledgers: dict[str, str] = {}
        self.function_signatures: dict[str, FunctionSignature] = {}
        self.fault_expr = "&fault"
        self.done_label = "nafs_done"
        self.fault_label = "nafs_fault"
        self.resume_label = "nafs_resume_dispatch"
        self.in_function = False
        self.handlers: list[HandlerCode] = []
        self.handler_counter = 0
        self.frame_counter = 0
        self.block_counter = 0
        self.cont_counter = 0
        self.cont_labels: list[int] = []
        self.active_rid = 0
        self.used_rid = False
        self.ledger_stack: list[list[str]] = [[]]
        self.entry_result = "nafs_result"

    def generate(self) -> str:
        self._prepass()
        self._prototypes()
        for name in self.analysis.functions:
            self._function(name)
        self._entry()
        return "\n".join(part for part in self.parts if part)

    def _prepass(self) -> None:
        state_index = 0
        ledger_index = 0
        handler_index = 0
        fn_ids: set[int] = set()

        def _collect_fn(node):
            if isinstance(node, (ast.Mashru, ast.Muqawala)):
                for n in ast.walk(node):
                    fn_ids.add(id(n))
                return
            if isinstance(node, ast.Node):
                for f in ast.fields(node):
                    v = getattr(node, f.name)
                    if isinstance(v, (list, tuple)):
                        for item in v:
                            if isinstance(item, ast.Node):
                                _collect_fn(item)
                    elif isinstance(v, ast.Node):
                        _collect_fn(v)

        _collect_fn(self.analysis.program.entry)
        for node in ast.walk(self.analysis.program):
            if isinstance(node, ast.StateBind):
                state_index += 1
                cname = f"nafs_v_{state_index}_{_ident(node.name)}"
                self.var_names[id(node)] = cname
                if id(node) not in fn_ids:
                    self.global_vars[node.name] = cname
                    self.parts.append(f"static nafs_i64 {cname};")
            elif isinstance(node, ast.DaftarDecl):
                ledger_index += 1
                cname = f"nafs_l_{ledger_index}_{_ident(node.name)}"
                self.ledger_names[id(node)] = cname
                self.global_ledgers[node.name] = cname
                self.parts.append(f"static NafsLedger {cname};")
            elif isinstance(node, ast.KhatarBlock):
                handler_index += 1
                hname = f"nafs_h_{handler_index}_active"
                self.handler_names[id(node)] = hname
                self.handler_labels[id(node)] = f"nafs_handler_{handler_index}"
                self.parts.append(f"static int {hname};")

    def _prototypes(self) -> None:
        for name, function in self.analysis.functions.items():
            params = list(function.params)
            c_params = [f"nafs_p_{_ident(param)}" for param in params]
            signature = FunctionSignature(
                name=name,
                params=params,
                c_params=c_params,
                return_type=function.return_type or "void",
            )
            self.function_signatures[name] = signature
            args = ", ".join(["nafs_i64 " + item for item in c_params] + ["NafsFault *fault"])
            self.parts.append(f"static nafs_i64 nafs_fn_{_ident(name)}({args});")

    def _resolve(self, name: str) -> str:
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        if name in self.global_vars:
            return self.global_vars[name]
        raise CodegenError(f"unresolved variable {name!r}")

    def _resolve_ledger(self, name: str) -> str:
        if name in self.global_ledgers:
            return self.global_ledgers[name]
        raise CodegenError(f"unresolved ledger {name!r}")

    def _emit(self, text: str) -> None:
        self.parts.append(text)

    def _new_block(self) -> int:
        self.block_counter += 1
        return self.block_counter

    def _new_cont(self) -> int:
        self.cont_counter += 1
        return self.cont_counter

    def _check(self, space: str) -> str:
        self.used_rid = True
        return (
            f"{space}if (!nafs_check({self.fault_expr})) "
            f"{{ nafs_resume = {self.active_rid}; goto {self.fault_label}; }}"
        )

    def _fault_goto(self, space: str) -> str:
        self.used_rid = True
        return f"{space}    nafs_resume = {self.active_rid}; goto {self.fault_label};"

    def _function(self, name: str) -> None:
        function = self.analysis.functions[name]
        signature = self.function_signatures[name]
        lines: list[str] = []
        args = ", ".join(["nafs_i64 " + item for item in signature.c_params] + ["NafsFault *fault"])
        lines.append(f"static nafs_i64 nafs_fn_{_ident(name)}({args}) {{")
        lines.append("    NafsFrameState nafs_saved = nafs_runtime;")
        lines.append("    nafs_i64 nafs_ret = 0;")
        lines.append("    int nafs_resume = 0;")
        lines.append("    int nafs_resume_stack[64];")
        lines.append("    int nafs_resume_depth = 0;")
        lines.append("    (void)nafs_resume;")
        lines.append("    (void)nafs_resume_stack;")
        lines.append("    (void)nafs_resume_depth;")
        self.handlers = []
        self.handler_counter = 0
        self.cont_labels = []
        self.active_rid = 0
        self.used_rid = False
        self.scopes.append(dict(zip(signature.params, signature.c_params)))
        self.in_function = True
        self.fault_expr = "fault"
        self.done_label = "nafs_fn_done"
        self.fault_label = "nafs_fn_fault"
        self.resume_label = "nafs_fn_resume"
        self.ledger_stack.append([])
        for contract_name in function.contracts:
            contract = self.analysis.contracts.get(contract_name)
            if contract is None:
                continue
            for stmt in contract.node.body:
                if isinstance(stmt, ast.AletheiaAssert):
                    expr = self._expr(stmt.condition, guard=True)
                    lines.append(f"    if (!({expr})) {{")
                    lines.append(
                        f"        nafs_fault_set(fault, NAFS_INQISAM, "
                        f"{_c_string('muqawala ' + contract_name + ' invariant failed')}, {stmt.line});"
                    )
                    lines.append("        goto nafs_fn_abort;")
                    lines.append("    }")
        lines.append(f"    nafs_text({_c_string('mashru ' + name + ' enter' + chr(10))});")
        lines.append("    nafs_budget_reset(&nafs_runtime);")
        body = self._statements(function.node.body, 1)
        lines.extend(body)
        lines.append("    goto nafs_fn_done;")
        lines.extend(self._handler_labels())
        lines.append("nafs_fn_fault:")
        lines.extend(self._handler_dispatch("fault"))
        lines.append("    goto nafs_fn_done;")
        lines.append("nafs_fn_done:")
        lines.append("    if (nafs_check(fault)) {")
        for ledger in self.ledger_stack[-1]:
            lines.append("        if (!nafs_ledger_seal(&" + ledger + ", fault)) {")
            lines.append("            nafs_resume = 0;")
            lines.append("            goto nafs_fn_fault;")
            lines.append("        }")
        lines.append("    }")
        lines.append(f"    nafs_text({_c_string('mashru ' + name + ' arbah ')});")
        lines.append("    nafs_say_i64(nafs_ret);")
        lines.append('    nafs_text("\\n");')
        lines.append("nafs_fn_abort:")
        lines.append("    nafs_runtime = nafs_saved;")
        lines.append("    return nafs_ret;")
        if self.handlers:
            lines.append("nafs_fn_resume:")
            lines.extend(self._resume_switch("nafs_fn_done"))
        lines.append("}")
        self.ledger_stack.pop()
        self.in_function = False
        self.fault_expr = "&fault"
        self.done_label = "nafs_done"
        self.fault_label = "nafs_fault"
        self.resume_label = "nafs_resume_dispatch"
        self.scopes.pop()
        self.handlers = []
        self._emit("\n".join(lines))

    def _entry(self) -> None:
        lines: list[str] = []
        lines.append("static int nafs_run(NafsSink sink) {")
        lines.append("    NafsFault fault;")
        lines.append("    nafs_i64 nafs_result = 0;")
        lines.append("    int nafs_resume = 0;")
        lines.append("    int nafs_resume_stack[64];")
        lines.append("    int nafs_resume_depth = 0;")
        lines.append("    fault.code = NAFS_OK;")
        lines.append("    fault.message = 0;")
        lines.append("    fault.line = 0;")
        lines.append("    nafs_sink = sink;")
        lines.append("    nafs_runtime.frame = NAFS_FRAME_EGO;")
        lines.append("    nafs_runtime.frame_depth = 0;")
        lines.append("    nafs_runtime.budget = 0;")
        lines.append("    nafs_runtime.spent = 0;")
        lines.append("    nafs_runtime.budget_set = 0;")
        lines.append("    (void)nafs_result;")
        lines.append("    (void)nafs_resume;")
        lines.append("    (void)nafs_resume_stack;")
        lines.append("    (void)nafs_resume_depth;")
        self.scopes = [{}]
        self.in_function = False
        self.fault_expr = "&fault"
        self.done_label = "nafs_done"
        self.fault_label = "nafs_fault"
        self.resume_label = "nafs_resume_dispatch"
        self.handlers = []
        self.handler_counter = 0
        self.cont_labels = []
        self.active_rid = 0
        self.used_rid = False
        self.ledger_stack = [[]]
        entry = self.analysis.program.entry
        lines.append(f"    nafs_text({_c_string('ritual ' + entry.name + ' ousia=' + entry.ontology + chr(10))});")
        lines.extend(self._statements(entry.body, 1))
        lines.append("    goto nafs_done;")
        lines.extend(self._handler_labels())
        lines.append("nafs_fault:")
        lines.extend(self._handler_dispatch("&fault"))
        lines.append("    goto nafs_done;")
        lines.append("nafs_done:")
        lines.append("    if (!nafs_check(&fault)) {")
        lines.append("        nafs_fault_emit(&fault);")
        lines.append("        return (int)fault.code;")
        lines.append("    }")
        for ledger in self.ledger_stack[0]:
            lines.append("    if (!nafs_ledger_seal(&" + ledger + ", &fault)) {")
            lines.append("        nafs_resume = 0;")
            lines.append("        goto nafs_fault;")
            lines.append("    }")
        lines.append('    nafs_text("nihaya clean\\n");')
        lines.append("    return 0;")
        if self.handlers:
            lines.append("nafs_resume_dispatch:")
            lines.extend(self._resume_switch("nafs_done"))
        lines.append("}")
        lines.append("int nafs_entry(NafsSink sink) {")
        lines.append("    return nafs_run(sink);")
        lines.append("}")
        self._emit("\n".join(lines))

    def _resume_switch(self, default_label: str) -> list[str]:
        lines: list[str] = []
        labels = list(dict.fromkeys(self.cont_labels))
        if not labels:
            lines.append(f"    goto {default_label};")
            return lines
        lines.append("    switch (nafs_resume) {")
        for rid in labels:
            lines.append(f"        case {rid}: goto nafs_cont_{rid};")
        lines.append(f"        default: goto {default_label};")
        lines.append("    }")
        return lines

    def _statements(self, statements: list[ast.Stmt], indent: int) -> list[str]:
        lines: list[str] = []
        space = "    " * indent
        block_id = self._new_block()
        lines.append(f"{space}nafs_u64 nafs_fd_{block_id} = nafs_runtime.frame_depth;")
        for stmt in statements:
            lines.extend(self._statement(stmt, indent))
        lines.append(f"{space}while (nafs_runtime.frame_depth > nafs_fd_{block_id}) {{ nafs_frame_pop(&nafs_runtime); }}")
        return lines

    def _statement(self, stmt: ast.Stmt, indent: int) -> list[str]:
        saved_rid = self.active_rid
        saved_used = self.used_rid
        rid = self._new_cont()
        self.active_rid = rid
        self.used_rid = False
        lines = self._statement_inner(stmt, indent)
        used = self.used_rid
        self.active_rid = saved_rid
        self.used_rid = saved_used
        if used and self.handlers:
            lines.append(f"nafs_cont_{rid}:")
            self.cont_labels.append(rid)
        return lines

    def _statement_inner(self, stmt: ast.Stmt, indent: int) -> list[str]:
        space = "    " * indent
        if isinstance(stmt, ast.FrameShift):
            frame = {"id": "NAFS_FRAME_ID", "ego": "NAFS_FRAME_EGO", "superego": "NAFS_FRAME_SUPEREGO"}[stmt.target]
            kairos = self._const_text(stmt.kairos)
            suffix = f" kairos={kairos}" if kairos else ""
            return [
                f"{space}nafs_frame_switch(&nafs_runtime, {frame});",
                f"{space}nafs_text({_c_string('frame ' + stmt.target + suffix + chr(10))});",
            ]
        if isinstance(stmt, ast.StateBind):
            cname = self.var_names[id(stmt)]
            self.scopes[-1][stmt.name] = cname
            value = self._expr(stmt.value) if stmt.value is not None else "0"
            if self.in_function:
                lines = [
                    f"{space}nafs_i64 {cname} = {value};",
                    self._check(space),
                ]
            else:
                lines = [
                    f"{space}{cname} = {value};",
                    self._check(space),
                ]
            lines.extend(
                [
                    f"{space}nafs_text({_c_string('state ' + stmt.name + '=')});",
                    f"{space}nafs_say_i64({cname});",
                    f'{space}nafs_text("\\n");',
                ]
            )
            return lines
        if isinstance(stmt, ast.DaftarDecl):
            cname = self.ledger_names[id(stmt)]
            self.ledger_stack[-1].append(cname)
            self.global_ledgers[stmt.name] = cname
            self.ledger_name_map[cname] = stmt.name
            lines = [
                f"{space}{cname}.debit = 0;",
                f"{space}{cname}.credit = 0;",
                f"{space}{cname}.live = 0;",
                f'{space}nafs_text({_c_string("daftar " + stmt.name + " opened" + chr(10))});',
            ]
            self.scopes.append({})
            lines.extend(self._statements(stmt.body, indent))
            self.scopes.pop()
            return lines
        if isinstance(stmt, ast.LedgerOp):
            ledger = self._resolve_ledger(stmt.ledger)
            if stmt.direction == "istithmar" and stmt.field_name == "debit":
                amount = self._expr(stmt.amount) if stmt.amount is not None else "0"
                self.used_rid = True
                return [
                    f"{space}if (!nafs_ledger_debit(&{ledger}, (nafs_i64)({amount}), {self.fault_expr})) "
                    f"{{ nafs_resume = {self.active_rid}; goto {self.fault_label}; }}",
                    f'{space}nafs_text({_c_string("ledger " + stmt.ledger + " istithmar debit=")});',
                    f"{space}nafs_say_i64((nafs_i64){ledger}.debit);",
                    f'{space}nafs_text(" credit=");',
                    f"{space}nafs_say_i64((nafs_i64){ledger}.credit);",
                    f'{space}nafs_text(" live=");',
                    f"{space}nafs_say_i64((nafs_i64){ledger}.live);",
                    f"{space}nafs_text({_c_string(chr(10))});",
                ]
            amount = self._expr(stmt.amount) if stmt.amount is not None else "0"
            settle = "1" if stmt.direction == "tasfiya" else "0"
            return [
                f"{space}nafs_ledger_credit(&{ledger}, (nafs_i64)({amount}), {settle}, {self.fault_expr});",
                self._check(space),
                f'{space}nafs_text({_c_string("ledger " + stmt.ledger + " tasfiya debit=")});',
                f"{space}nafs_say_i64((nafs_i64){ledger}.debit);",
                f'{space}nafs_text(" credit=");',
                f"{space}nafs_say_i64((nafs_i64){ledger}.credit);",
                f'{space}nafs_text(" live=");',
                f"{space}nafs_say_i64((nafs_i64){ledger}.live);",
                f"{space}nafs_text({_c_string(chr(10))});",
            ]
        if isinstance(stmt, ast.RaasmalDecl):
            value = self._expr(stmt.amount)
            simple = re.match(r"^[A-Za-z_][A-Za-z0-9_]*$|^-?\d+$", value) is not None
            lines: list[str] = []
            if simple:
                chosen = value
            else:
                self.frame_counter += 1
                chosen = f"nafs_ras_{self.frame_counter}"
                lines.append(f"{space}nafs_i64 {chosen} = {value};")
            lines.extend(
                [
                    f"{space}if ({chosen} < 0) {{",
                    f"        nafs_fault_set({self.fault_expr}, NAFS_IFLAS, \"negative raasmal\", {stmt.line});",
                    self._fault_goto(space + "    "),
                    f"{space}}}",
                    f"{space}nafs_budget_set(&nafs_runtime, (nafs_u64)({chosen}));",
                    self._check(space),
                    f'{space}nafs_text("raasmal ");',
                    f"{space}nafs_say_i64({chosen});",
                    f'{space}nafs_text("\\n");',
                ]
            )
            return lines
        if isinstance(stmt, ast.Sharika):
            lines = [
                f"{space}nafs_text({_c_string('sharika ' + stmt.name + ' enter' + chr(10))});",
                f"{space}{{",
                f"{space}    NafsFrameState nafs_saved_company = nafs_runtime;",
                f"{space}    nafs_budget_reset(&nafs_runtime);",
            ]
            self.scopes.append({})
            self.ledger_stack.append([])
            lines.extend(self._statements(stmt.body, indent + 1))
            local_ledgers = sorted(
                self.ledger_stack[-1], key=lambda item: self.ledger_name_map.get(item, item)
            )
            for ledger in local_ledgers:
                self.used_rid = True
                lines.append(f"{space}    if (!nafs_ledger_seal(&{ledger}, {self.fault_expr})) {{")
                lines.append(f"        nafs_resume = {self.active_rid}; goto {self.fault_label};")
                lines.append(f"{space}    }}")
            lines.append(f"{space}    nafs_runtime = nafs_saved_company;")
            self.ledger_stack.pop()
            self.scopes.pop()
            if local_ledgers:
                lines.append(f'{space}    nafs_text({_c_string("sharika " + stmt.name + " seal ")});')
                for i, ledger in enumerate(local_ledgers):
                    orig = self.ledger_name_map.get(ledger, ledger)
                    sep = ", " if i > 0 else ""
                    lines.append(f'{space}    nafs_text({_c_string(sep + orig + ":")});')
                    lines.append(f"{space}    nafs_say_i64((nafs_i64){ledger}.debit);")
                    lines.append(f'{space}    nafs_text("/");')
                    lines.append(f"{space}    nafs_say_i64((nafs_i64){ledger}.credit);")
                    lines.append(f'{space}    nafs_text("/");')
                    lines.append(f"{space}    nafs_say_i64((nafs_i64){ledger}.live);")
                lines.append(f'{space}    nafs_text({_c_string(chr(10))});')
            else:
                lines.append(f'{space}    nafs_text({_c_string("sharika " + stmt.name + " seal void" + chr(10))});')
            lines.append(f"{space}}}")
            return lines
        if isinstance(stmt, ast.Muqawala):
            return []
        if isinstance(stmt, ast.Mashru):
            return []
        if isinstance(stmt, ast.ControlFlow):
            if stmt.kind == "iza_kan" and stmt.condition is not None:
                lines = [f"{space}if ({self._expr(stmt.condition, guard=True)}) {{"]
                self.scopes.append({})
                lines.extend(self._statements(stmt.body, indent + 1))
                self.scopes.pop()
                if stmt.orelse is not None:
                    lines.append(f"{space}}} else {{")
                    self.scopes.append({})
                    lines.extend(self._statements(stmt.orelse, indent + 1))
                    self.scopes.pop()
                lines.append(f"{space}}}")
                return lines
            lines = [f"{space}{{"]
            self.scopes.append({})
            lines.extend(self._statements(stmt.body, indent + 1))
            self.scopes.pop()
            if stmt.orelse is not None:
                lines.append(f"{space}}} else {{")
                self.scopes.append({})
                lines.extend(self._statements(stmt.orelse, indent + 1))
                self.scopes.pop()
            lines.append(f"{space}}}")
            return lines
        if isinstance(stmt, ast.ThymosLoop):
            self.frame_counter += 1
            idx = self.frame_counter
            limit = self._expr(stmt.limit)
            loop_name = f"{stmt.kind}:{stmt.line}"
            strict = stmt.kind == "thymos"
            lines = [
                f"{space}{{",
                f"{space}    nafs_u64 nafs_fd_{idx} = nafs_runtime.frame_depth;",
                f"{space}    nafs_i64 nafs_lim_{idx} = (nafs_i64)({limit});",
                f"{space}    nafs_i64 nafs_i_{idx} = 0;",
                f"{space}    if (nafs_lim_{idx} <= 0) {{",
                f"        nafs_fault_set({self.fault_expr}, NAFS_INQISAM, \"kairos limit must be positive\", {stmt.line});",
                self._fault_goto(space + "        "),
                f"{space}    }}",
                f"{space}    while (1) {{",
                f"{space}        if (nafs_i_{idx} >= nafs_lim_{idx}) {{",
            ]
            if strict:
                lines.extend(
                    [
                        f"            nafs_fault_set({self.fault_expr}, NAFS_IFLAS, "
                        f"{_c_string('thymos exhausted at ' + loop_name)}, {stmt.line});",
                        self._fault_goto(space + "            "),
                    ]
                )
            else:
                lines.append("            break;")
            lines.extend(
                [
                    f"{space}        }}",
                    f"{space}        if (!({self._expr(stmt.condition, guard=True)})) {{ break; }}",
                ]
            )
            self.scopes.append({})
            lines.extend(self._statements(stmt.body, indent + 2))
            self.scopes.pop()
            lines.extend(
                [
                    f"{space}        nafs_i_{idx}++;",
                    f'{space}        nafs_text({_c_string("kairos " + loop_name + " tick ")});',
                    f"{space}        nafs_say_i64(nafs_i_{idx});",
                    f'{space}        nafs_text("/");',
                    f"{space}        nafs_say_i64(nafs_lim_{idx});",
                    f'{space}        nafs_text({_c_string(chr(10))});',
                    f"{space}    }}",
                    f'{space}    nafs_text({_c_string("kairos " + loop_name + " settle ")});',
                    f"{space}    nafs_say_i64(nafs_i_{idx});",
                    f'{space}    nafs_text("/");',
                    f"{space}    nafs_say_i64(nafs_lim_{idx});",
                    f'{space}    nafs_text({_c_string(chr(10))});',
                    f"{space}    while (nafs_runtime.frame_depth > nafs_fd_{idx}) {{ nafs_frame_pop(&nafs_runtime); }}",
                    f"{space}}}",
                ]
            )
            return lines
        if isinstance(stmt, ast.KhatarBlock):
            self.handler_counter += 1
            label = self.handler_labels[id(stmt)]
            active = self.handler_names[id(stmt)]
            self.scopes.append({})
            code = "\n".join(self._statements(stmt.body, 0))
            self.scopes.pop()
            kind = stmt.fault_kind or "*"
            self.handlers.append(HandlerCode(kind, code, label, active))
            return [f"{space}{active} = 1;"]
        if isinstance(stmt, ast.TelosArbah):
            value = self._expr(stmt.value)
            if self.in_function:
                return [
                    f"{space}nafs_ret = {value};",
                    self._check(space),
                    f"{space}goto {self.done_label};",
                ]
            return [
                f"{space}nafs_result = {value};",
                self._check(space),
                f'{space}nafs_text("arbah ");',
                f"{space}nafs_say_i64(nafs_result);",
                f'{space}nafs_text("\\n");',
            ]
        if isinstance(stmt, ast.AletheiaAssert):
            value = self._expr(stmt.condition)
            return [
                f"{space}if (!({value})) {{",
                f"        nafs_fault_set({self.fault_expr}, NAFS_INQISAM, \"aletheia invariant failed\", {stmt.line});",
                self._fault_goto(space + "    "),
                f"{space}}}",
            ]
        if isinstance(stmt, ast.Assignment):
            cname = self._resolve(stmt.target)
            value = self._expr(stmt.value)
            return [
                f"{space}{cname} = {value};",
                self._check(space),
            ]
        if isinstance(stmt, ast.Say):
            lines: list[str] = []
            for value in stmt.values:
                if isinstance(value, ast.StringLit):
                    lines.append(f"{space}nafs_text({_c_string('qal ' + value.value + chr(10))});")
                else:
                    self.frame_counter += 1
                    temp = f"nafs_say_{self.frame_counter}"
                    lines.append(f"{space}nafs_i64 {temp} = (nafs_i64)({self._expr(value)});")
                    lines.append(self._check(space))
                    lines.append(f'{space}nafs_text("qal ");')
                    lines.append(f"{space}nafs_say_i64({temp});")
                    lines.append(f'{space}nafs_text("\\n");')
            return lines
        if isinstance(stmt, ast.NomosLaw):
            condition = self._expr(stmt.condition, guard=True)
            message = stmt.message or "nomos law failed"
            return [
                f"{space}if (!({condition})) {{",
                f"        nafs_fault_set({self.fault_expr}, NAFS_APORIA, {_c_string(message)}, {stmt.line});",
                self._fault_goto(space + "    "),
                f"{space}}}",
            ]
        if isinstance(stmt, ast.TheoriaTrace):
            lines: list[str] = []
            for value in stmt.values:
                if isinstance(value, ast.StringLit):
                    lines.append(f"{space}nafs_text({_c_string('theoria ' + value.value + chr(10))});")
                else:
                    self.frame_counter += 1
                    temp = f"nafs_theoria_{self.frame_counter}"
                    lines.append(f"{space}nafs_i64 {temp} = (nafs_i64)({self._expr(value)});")
                    lines.append(self._check(space))
                    lines.append(f'{space}nafs_text("theoria ");')
                    lines.append(f"{space}nafs_say_i64({temp});")
                    lines.append(f'{space}nafs_text("\\n");')
            return lines
        if isinstance(stmt, ast.DialogosRead):
            raise CodegenError(
                "dialogos reads the simulator input stream and has no freestanding form"
            )
        if isinstance(stmt, ast.Katharsis):
            ledger = self._resolve_ledger(stmt.ledger)
            return [
                f"{space}nafs_ledger_credit(&{ledger}, 0, 1, {self.fault_expr});",
                self._check(space),
                f'{space}nafs_text({_c_string("ledger " + stmt.ledger + " katharsis debit=")});',
                f"{space}nafs_say_i64((nafs_i64){ledger}.debit);",
                f'{space}nafs_text(" credit=");',
                f"{space}nafs_say_i64((nafs_i64){ledger}.credit);",
                f'{space}nafs_text(" live=");',
                f"{space}nafs_say_i64((nafs_i64){ledger}.live);",
                f"{space}nafs_text({_c_string(chr(10))});",
            ]
        if isinstance(stmt, ast.Syllogismos):
            lines: list[str] = []
            for index, branch in enumerate(stmt.branches):
                header = "if" if index == 0 else "} else if"
                lines.append(f"{space}{header} ({self._expr(branch.condition, guard=True)}) {{")
                self.scopes.append({})
                lines.extend(self._statements(branch.body, indent + 1))
                self.scopes.pop()
            if stmt.orelse is not None:
                lines.append(f"{space}}} else {{")
                self.scopes.append({})
                lines.extend(self._statements(stmt.orelse, indent + 1))
                self.scopes.pop()
            lines.append(f"{space}}}")
            return lines
        if isinstance(stmt, ast.FaultRaise):
            code = {
                "inqisam": "NAFS_INQISAM",
                "khasara": "NAFS_KHASARA",
                "iflas": "NAFS_IFLAS",
                "aporia": "NAFS_APORIA",
            }[stmt.kind]
            return [
                f"{space}nafs_fault_set({self.fault_expr}, {code}, \"explicit fault\", {stmt.line});",
                self._fault_goto(space),
            ]
        if isinstance(stmt, ast.TijaraBlock):
            self.frame_counter += 1
            idx = self.frame_counter
            amount = self._expr(stmt.amount) if stmt.amount is not None else "0"
            lines = [
                f"{space}{{",
                f"{space}    nafs_i64 nafs_tij_{idx} = (nafs_i64)({amount});",
                self._check(space + "    "),
                f'{space}    nafs_text("tijara amount=");',
                f"{space}    nafs_say_i64(nafs_tij_{idx});",
                f'{space}    nafs_text("\\n");',
            ]
            self.scopes.append({})
            lines.extend(self._statements(stmt.body, indent + 1))
            self.scopes.pop()
            lines.append(f"{space}}}")
            return lines
        if isinstance(stmt, ast.ExprStmt):
            value = self._expr(stmt.value)
            return [
                f"{space}(void)({value});",
                self._check(space),
            ]
        raise CodegenError(f"unsupported statement {type(stmt).__name__}")

    def _expr(self, expr: ast.Expr, guard: bool = False) -> str:
        if isinstance(expr, ast.IntLit):
            return str(expr.value)
        if isinstance(expr, ast.BoolLit):
            return "1" if expr.value else "0"
        if isinstance(expr, ast.StringLit):
            return "0"
        if isinstance(expr, ast.Name):
            if expr.value == "ananke":
                return "1"
            return self._resolve(expr.value)
        if isinstance(expr, ast.FieldAccess):
            if isinstance(expr.base, ast.Name):
                ledger = self._resolve_ledger(expr.base.value)
                field = "live" if expr.field_name == "live" else expr.field_name
                if expr.field_name == "balance":
                    return f"((nafs_i64)({ledger}.debit - {ledger}.credit))"
                return f"((nafs_i64){ledger}.{field})"
            return "0"
        if isinstance(expr, ast.UnaryExpr):
            operand = self._expr(expr.operand, guard)
            if expr.op == "!":
                return f"(!({operand}))"
            if expr.op == "~":
                return f"(~({operand}))"
            if expr.op == "-":
                return f"nafs_neg({operand}, {self.fault_expr})"
            if expr.op == "khaos":
                return f"nafs_khaos({operand}, {self.fault_expr})"
            return operand
        if isinstance(expr, ast.BinaryExpr):
            left = self._expr(expr.left, guard)
            right = self._expr(expr.right, guard)
            op = expr.op
            if op == "+":
                return f"nafs_add({left}, {right}, {self.fault_expr})"
            if op == "-":
                return f"nafs_sub({left}, {right}, {self.fault_expr})"
            if op == "*":
                return f"nafs_mul({left}, {right}, {self.fault_expr})"
            if op == "/":
                return f"nafs_div({left}, {right}, {self.fault_expr})"
            if op == ">":
                helper = "nafs_guard_gt" if guard else "nafs_gt"
                return f"{helper}({left}, {right}, {self.fault_expr})"
            if op == "<":
                return f"nafs_lt({left}, {right}, {self.fault_expr})"
            if op == "<=":
                return f"nafs_le({left}, {right}, {self.fault_expr})"
            if op == ">=":
                return f"nafs_ge({left}, {right}, {self.fault_expr})"
            if op == "==":
                return f"nafs_eq({left}, {right}, {self.fault_expr})"
            if op == "!=":
                return f"nafs_ne({left}, {right}, {self.fault_expr})"
            if op == "&&":
                return f"(({left}) && ({right}))"
            if op == "||":
                return f"(({left}) || ({right}))"
            if op == "->":
                return right
            if op == "~=":
                return f"nafs_eq({left}, {right}, {self.fault_expr})"
            return left
        if isinstance(expr, ast.Call):
            if expr.callee == "logos":
                return f"(({self._expr(expr.args[0].value, guard)}) != 0)"
            if expr.callee in {"chronos", "entelecheia"}:
                return self._expr(expr.args[0].value, guard)
            signature = self.function_signatures.get(expr.callee)
            if signature is None:
                return "0"
            supplied: dict[str, ast.Argument] = {}
            positionals: list[ast.Argument] = []
            for arg in expr.args:
                if arg.name is None:
                    positionals.append(arg)
                else:
                    supplied[arg.name] = arg
            values: list[str] = []
            pos = 0
            for param in signature.params:
                if param in supplied:
                    values.append(self._expr(supplied[param].value, guard))
                elif pos < len(positionals):
                    values.append(self._expr(positionals[pos].value, guard))
                    pos += 1
                else:
                    values.append("0")
            values.append(self.fault_expr)
            return f"nafs_fn_{_ident(expr.callee)}({', '.join(values)})"
        raise CodegenError(f"unsupported expression {type(expr).__name__}")

    def _handler_labels(self) -> list[str]:
        lines: list[str] = []
        for handler in self.handlers:
            lines.append(f"{handler.label}:")
            lines.append("    {")
            lines.append("    NafsFrameState nafs_handler_saved = nafs_runtime;")
            for line in handler.code.splitlines():
                lines.append("    " + line)
            lines.append("        nafs_runtime = nafs_handler_saved;")
            lines.append("    }")
            lines.append("    nafs_resume = nafs_resume_stack[--nafs_resume_depth];")
            lines.append(f"    goto {self.resume_label};")
        return lines

    def _handler_dispatch(self, fault_expr: str) -> list[str]:
        lines: list[str] = []
        for handler in reversed(self.handlers):
            condition = (
                f"({fault_expr})->code != NAFS_OK"
                if handler.kind == "*"
                else f"({fault_expr})->code == NAFS_{handler.kind.upper()}"
            )
            lines.append(f"    if ({handler.active} && {condition}) {{")
            lines.append(f"        {handler.active} = 0;")
            lines.append(f"        nafs_khatar_caught({fault_expr});")
            lines.append("        nafs_resume_stack[nafs_resume_depth++] = nafs_resume;")
            lines.append(f"        ({fault_expr})->code = NAFS_OK;")
            lines.append(f"        ({fault_expr})->message = 0;")
            lines.append(f"        goto {handler.label};")
            lines.append("    }")
        return lines

    @staticmethod
    def _const_text(expr: ast.Expr | None) -> str:
        if expr is None:
            return ""
        if isinstance(expr, ast.Name):
            return expr.value
        if isinstance(expr, ast.IntLit):
            return str(expr.value)
        if isinstance(expr, ast.StringLit):
            return expr.value
        return ""


def generate_c(analysis: Analysis) -> str:
    return CGenerator(analysis).generate()


def _scan_c_delimiters(source: str) -> list[str]:
    issues: list[str] = []
    pairs = {")": "(", "]": "[", "}": "{"}
    stack: list[tuple[str, int]] = []
    index = 0
    line = 1
    while index < len(source):
        ch = source[index]
        if ch == "\n":
            line += 1
            index += 1
            continue
        if ch == "/" and index + 1 < len(source) and source[index + 1] == "/":
            while index < len(source) and source[index] != "\n":
                index += 1
            continue
        if ch == "/" and index + 1 < len(source) and source[index + 1] == "*":
            index += 2
            while index + 1 < len(source) and not (source[index] == "*" and source[index + 1] == "/"):
                if source[index] == "\n":
                    line += 1
                index += 1
            index += 2
            continue
        if ch in {'"', "'"}:
            quote = ch
            index += 1
            while index < len(source):
                if source[index] == "\\":
                    index += 2
                    continue
                if source[index] == quote:
                    index += 1
                    break
                if source[index] == "\n":
                    line += 1
                index += 1
            continue
        if ch in "([{":
            stack.append((ch, line))
        elif ch in ")]}":
            if not stack or stack[-1][0] != pairs[ch]:
                issues.append(f"unmatched {ch} at line {line}")
            else:
                stack.pop()
        index += 1
    for opener, line in stack:
        issues.append(f"unclosed {opener} at line {line}")
    return issues


def validate_c(source: str) -> list[str]:
    issues: list[str] = []
    if "#include" in source:
        issues.append("freestanding output must not include headers")
    for typedef in ("nafs_u8", "nafs_i8", "nafs_u16", "nafs_i16", "nafs_u32", "nafs_i32", "nafs_u64", "nafs_i64"):
        if "typedef" not in source or typedef not in source:
            issues.append(f"missing fixed-width typedef {typedef}")
    for name in ("nafs_entry", "nafs_run", "nafs_ledger_debit", "nafs_ledger_credit", "nafs_budget_check"):
        if name not in source:
            issues.append(f"missing runtime symbol {name}")
    for marker in ("TODO", "FIXME", "stub"):
        if marker in source:
            issues.append(f"forbidden placeholder {marker}")
    issues.extend(_scan_c_delimiters(source))
    for number, line in enumerate(source.splitlines(), 1):
        if line.count('"') % 2 == 1 and not line.rstrip().endswith("\\"):
            issues.append(f"unterminated string literal at line {number}")
    return issues
