import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from compiler.bytecode import BytecodeProgram, CodeObject, Instruction, compile_bytecode
from compiler.parser import parse
from compiler.sema import analyze
from compiler.vm import VM


class PersistenceTest(unittest.TestCase):
    def _empty_vm(self):
        dummy = BytecodeProgram(
            name="kernel",
            entry=CodeObject("empty", (), "void", [Instruction("halt")], kind="entry"),
            functions={},
            contracts={},
        )
        return VM(dummy)

    def test_persistent_global_state(self):
        vm = self._empty_vm()
        src1 = (
            "marhabam ana p1 kaiva halok [ousia: mudir]\n"
            "kan x pathos int = 5\n"
            "qal x\n"
            "nihaya\n"
        )
        a1 = analyze(parse(src1, "p1.nafs"))
        p1 = compile_bytecode(a1)
        vm.merge_program(p1)
        r1 = vm.execute_code(p1.entry)
        self.assertEqual(r1.status, "ok")
        self.assertIn("qal 5", r1.stdout)

        src2 = (
            "marhabam ana p2 kaiva halok [ousia: mudir]\n"
            "x ~= x + 7\n"
            "qal x\n"
            "nihaya\n"
        )
        a2 = analyze(parse(src2, "p2.nafs"), seed=a1)
        p2 = compile_bytecode(a2)
        vm.merge_program(p2)
        r2 = vm.execute_code(p2.entry)
        self.assertEqual(r2.status, "ok")
        self.assertIn("qal 12", r2.stdout)

    def test_persistent_functions(self):
        vm = self._empty_vm()
        src1 = (
            "marhabam ana lib kaiva halok [ousia: mudir]\n"
            "muqawala add_sig(ethos a: pathos int, ethos b: pathos int) telos arbah int do\n"
            "    aletheia a >= 0\n"
            "nihaya\n"
            "mashru add(muqawala add_sig) do\n"
            "    telos arbah a + b\n"
            "nihaya\n"
            "telos arbah 0\n"
            "nihaya\n"
        )
        a1 = analyze(parse(src1, "lib.nafs"))
        p1 = compile_bytecode(a1)
        vm.merge_program(p1)

        src2 = (
            "marhabam ana use kaiva halok [ousia: mudir]\n"
            "qal add(3, 4)\n"
            "nihaya\n"
        )
        a2 = analyze(parse(src2, "use.nafs"), seed=a1)
        p2 = compile_bytecode(a2)
        vm.merge_program(p2)
        r2 = vm.execute_code(p2.entry)
        self.assertEqual(r2.status, "ok")
        self.assertIn("qal 7", r2.stdout)


if __name__ == "__main__":
    unittest.main()
