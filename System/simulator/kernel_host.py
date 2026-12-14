import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2] / "NafsLogos"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from compiler import ast_nodes as ast
from compiler.bytecode import BytecodeProgram, CodeObject, Instruction, compile_bytecode
from compiler.parser import parse
from compiler.sema import analyze
from compiler.vm import VM, VmFault


KERNEL_DIR = pathlib.Path(__file__).resolve().parents[1] / "kernel"
KERNEL_ORDER = ("panic.nafs", "memory.nafs", "scheduler.nafs", "fs.nafs", "shell.nafs", "boot.nafs")


class KernelHost:
    def __init__(self):
        self.vm = None
        self.seed = None
        self.console = []
        self.ticks_total = 0
        self.reaped = 0
        self.last_output = []
        self.frame = "ego"

    def _empty_vm(self):
        dummy = BytecodeProgram(
            name="kernel",
            entry=CodeObject("empty", (), "void", [Instruction("halt")], kind="entry"),
            functions={},
            contracts={},
        )
        return VM(dummy)

    def load_module(self, name):
        path = KERNEL_DIR / name
        src = path.read_text(encoding="utf-8")
        a = analyze(parse(src, name), seed=self.seed)
        p = compile_bytecode(a)
        if self.vm is None:
            self.vm = self._empty_vm()
        self.vm.merge_program(p)
        result = self.vm.execute_code(p.entry)
        self.console.append(result.stdout)
        self.seed = a
        return result

    def boot(self):
        self.frame = "ego"
        for name in KERNEL_ORDER:
            self.load_module(name)
        return self.console

    def call(self, name, args):
        self.last_output = []
        if self.vm is None:
            return None, VmFault("inqisam", "kernel is not booted", 0)
        self.vm.lines = []
        try:
            value = self.vm.call_mashru(name, args)
            self.last_output = list(self.vm.lines)
            return value, None
        except VmFault as fault:
            self.last_output = list(self.vm.lines)
            return None, fault

    def spawn(self, pid, budget):
        return self.call("sched_spawn", [pid, budget])

    def tick(self):
        self.ticks_total += 1
        value, fault = self.call("sched_tick", [])
        if fault is not None:
            if fault.kind == "iflas":
                self.reaped += 1
                return "reap"
            return "fault:" + fault.kind
        return value

    def eval_line(self, line):
        line = line.replace("\ufeff", "").strip()
        source = (
            "marhabam ana jit kaiva halok [ousia: mudir]\n"
            + line + "\n"
            + "nihaya\n"
        )
        self.last_output = []
        if self.vm is None:
            self.vm = self._empty_vm()
        try:
            a = analyze(parse(source, "<agora>"), seed=self.seed)
            p = compile_bytecode(a)
            self.vm.merge_program(p)
            self.vm.lines = []
            self.vm.frame = self.frame
            result = self.vm.execute_code(p.entry)
            for stmt in a.program.entry.body:
                if isinstance(stmt, ast.FrameShift) and stmt.kairos is None:
                    self.frame = stmt.target
            self.last_output = list(result.output)
            self.seed = a
            return result
        except Exception as exc:
            self.last_output = list(self.vm.lines)
            return exc
