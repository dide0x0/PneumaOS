import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2] / "NafsLogos"
SYSTEM = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from compiler.bytecode import BytecodeProgram, CodeObject, Instruction, compile_bytecode
from compiler.parser import parse
from compiler.sema import analyze
from compiler.vm import VM, VmFault


def _new_vm():
    dummy = BytecodeProgram(
        name="kernel",
        entry=CodeObject("empty", (), "void", [Instruction("halt")], kind="entry"),
        functions={},
        contracts={},
    )
    return VM(dummy)


def _load(vm, path, seed):
    src = pathlib.Path(path).read_text(encoding="utf-8")
    a = analyze(parse(src, pathlib.Path(path).name), seed=seed)
    p = compile_bytecode(a)
    vm.merge_program(p)
    vm.execute_code(p.entry)
    return a


class MemoryKernelTest(unittest.TestCase):
    def _boot(self):
        vm = _new_vm()
        a1 = _load(vm, SYSTEM / "kernel" / "panic.nafs", None)
        a2 = _load(vm, SYSTEM / "kernel" / "memory.nafs", a1)
        return vm, a2

    def test_alloc_and_free(self):
        vm, _ = self._boot()
        self.assertEqual(vm.call_mashru("khazina_alloc", [1, 100]), 100)
        self.assertEqual(vm.call_mashru("khazina_alloc", [2, 50]), 150)
        self.assertEqual(vm.call_mashru("khazina_free", [30]), 120)

    def test_alloc_overdraft_raises_iflas(self):
        vm, _ = self._boot()
        self.assertEqual(vm.call_mashru("khazina_alloc", [1, 4000]), 4000)
        with self.assertRaises(VmFault) as ctx:
            vm.call_mashru("khazina_alloc", [2, 100])
        self.assertEqual(ctx.exception.kind, "iflas")

    def test_free_more_than_live_raises_iflas(self):
        vm, _ = self._boot()
        with self.assertRaises(VmFault) as ctx:
            vm.call_mashru("khazina_free", [10])
        self.assertEqual(ctx.exception.kind, "iflas")

    def test_invariant_after_sequence(self):
        vm, _ = self._boot()
        vm.call_mashru("khazina_alloc", [1, 200])
        vm.call_mashru("khazina_alloc", [2, 300])
        vm.call_mashru("khazina_free", [100])
        live = vm.call_mashru("khazina_free", [50])
        self.assertEqual(live, 350)


if __name__ == "__main__":
    unittest.main()
