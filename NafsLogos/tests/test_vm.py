import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from compiler.bytecode import compile_bytecode  # noqa: E402
from compiler.parser import parse  # noqa: E402
from compiler.sema import analyze  # noqa: E402
from compiler.vm import run_bytecode, run_source  # noqa: E402

EXAMPLES = ROOT / "examples"
SPEC = ROOT / "SPEC.md"
CANONICAL = pathlib.Path(__file__).with_name("canonical.nafs")


def expected_spec_outputs() -> dict[str, str]:
    spec = SPEC.read_text(encoding="utf-8").replace("\r\n", "\n")
    sections = re.findall(r"^### Example: ([^\n]+)\n(.*?)(?=^### Example: |\Z)", spec, re.MULTILINE | re.DOTALL)
    outputs: dict[str, str] = {}
    for name, body in sections:
        match = re.search(r"Expected VM output:\s*\n```text\n(.*?)\n```", body, re.DOTALL)
        if match is not None:
            outputs[name.strip()] = match.group(1) + "\n"
    return outputs


class VmTest(unittest.TestCase):
    def test_all_examples_match_spec(self):
        expected = expected_spec_outputs()
        self.assertEqual(len(expected), 7)
        for name, text in expected.items():
            with self.subTest(example=name):
                source = (EXAMPLES / name).read_text(encoding="utf-8")
                result = run_source(source, name)
                self.assertEqual(result.status, "ok")
                self.assertEqual(result.stdout + "\n", text)

    def test_all_examples_are_deterministic(self):
        for path in sorted(EXAMPLES.glob("*.nafs")):
            with self.subTest(path=path.name):
                source = path.read_text(encoding="utf-8")
                first = run_source(source, path.name)
                second = run_source(source, path.name)
                self.assertEqual(first.output, second.output)
                self.assertEqual(first.status, second.status)
                self.assertEqual(first.value, second.value)

    def test_canonical_execution(self):
        source = CANONICAL.read_text(encoding="utf-8")
        result = run_source(source, "canonical.nafs")
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.value, 39)
        lines = result.stdout.splitlines()
        self.assertEqual(lines[0], "ritual ali ousia=mudir")
        self.assertEqual(lines[1], "frame ego kairos=ananke")
        self.assertIn("ledger d istithmar debit=32 credit=0 live=32", lines)
        self.assertIn("ledger d tasfiya debit=32 credit=32 live=0", lines)
        self.assertEqual(lines[-2], "sharika tijara seal d:32/32/0")
        self.assertEqual(lines[-1], "nihaya clean")
        self.assertEqual(result.frame, "ego")

    def test_bytecode_required_opcodes(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "sir superego\n"
            "aletheia 1 == 1\n"
            "sir id\n"
            "kan x pathos int = 1\n"
            "x ~= x + 1\n"
            "sir ego\n"
            "kan daftar d : eidos do\n"
            "    raasmal 16\n"
            "    ma_dama d.debit < 2 kairos=2 do\n"
            "        istithmar hyle 1 -> d.debit\n"
            "        istithmar hyle 1 -> d.credit\n"
            "    nihaya\n"
            "    tasfiya(d)\n"
            "nihaya\n"
            "khatar khasara -> qal \"handled\"\n"
            "khasara \"loss\"\n"
            "telos arbah x\n"
            "nihaya\n"
        )
        analysis = analyze(parse(source, "opcodes.nafs"))
        program = compile_bytecode(analysis)
        required = {
            "frame_push", "frame_pop", "ledger_debit", "ledger_credit",
            "budget_check", "kairos_tick", "assert_aletheia", "fault_raise",
        }
        self.assertTrue(required.issubset(set(program.opcodes)), sorted(required - set(program.opcodes)))
        self.assertIn("stmt", program.opcodes)
        self.assertIn("handler_push", program.opcodes)

    def test_uncaught_iflas_for_unbalanced_ledger(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "kan daftar d : eidos do\n"
            "    istithmar hyle 3 -> d.debit\n"
            "nihaya\n"
            "telos arbah 0\n"
            "nihaya\n"
        )
        result = run_source(source, "unbalanced.nafs")
        self.assertEqual(result.status, "fault")
        self.assertEqual(result.fault_kind, "iflas")
        self.assertIn("fault iflas unbalanced daftar d at entry: 3!=0", result.stdout)

    def test_thymos_exhaustion_raises_iflas(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "kan x pathos int = 0\n"
            "thymos x < 2 kairos=2 do\n"
            "    x ~= x\n"
            "nihaya\n"
            "telos arbah 0\n"
            "nihaya\n"
        )
        result = run_source(source, "thymos.nafs")
        self.assertEqual(result.status, "fault")
        self.assertEqual(result.fault_kind, "iflas")
        self.assertIn("thymos exhausted", result.fault_message)

    def test_khatar_catches_khasara_and_resumes(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "khatar khasara -> qal \"ok\"\n"
            "khasara \"loss\"\n"
            "qal \"after\"\n"
            "telos arbah 0\n"
            "nihaya\n"
        )
        result = run_source(source, "khasara.nafs")
        self.assertEqual(result.status, "ok")
        self.assertIn("khatar khasara caught", result.output)
        self.assertIn("qal ok", result.output)
        self.assertIn("qal after", result.output)
        self.assertEqual(result.output[-1], "nihaya clean")

    def test_budget_failure_is_caught_before_debit(self):
        source = (EXAMPLES / "iflas_khatar.nafs").read_text(encoding="utf-8")
        result = run_source(source, "iflas_khatar.nafs")
        self.assertEqual(result.status, "ok")
        self.assertIn("khatar iflas caught", result.output)
        self.assertIn("ledger hisab istithmar debit=9 credit=0 live=9", result.output)
        self.assertFalse(any("debit=24" in line for line in result.output))
        self.assertIn("ledger hisab tasfiya debit=9 credit=9 live=0", result.output)

    def test_contract_invariant_failure(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "muqawala c(ethos x: pathos int) telos arbah int do\n"
            "    aletheia logos(x > 0)\n"
            "nihaya\n"
            "mashru f(muqawala c) do\n"
            "    telos arbah x\n"
            "nihaya\n"
            "qal f(x=0)\n"
            "telos arbah 0\n"
            "nihaya\n"
        )
        result = run_source(source, "contract.nafs")
        self.assertEqual(result.status, "fault")
        self.assertEqual(result.fault_kind, "inqisam")
        self.assertIn("muqawala c invariant failed", result.fault_message)

    def test_khaos_requires_id_at_runtime_and_sema(self):
        good = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "sir id\n"
            "kan x khaos int = khaos 5\n"
            "qal x\n"
            "sir ego\n"
            "telos arbah 0\n"
            "nihaya\n"
        )
        result = run_source(good, "khaos.nafs")
        self.assertEqual(result.status, "ok")
        self.assertIn("qal 5", result.output)

    def test_execution_result_helpers(self):
        source = (EXAMPLES / "hello_ritual.nafs").read_text(encoding="utf-8")
        result = run_source(source, "hello_ritual.nafs")
        self.assertTrue(result.ok)
        self.assertEqual(result.fault_kind, None)
        self.assertEqual(result.fault_message, "")
        self.assertEqual(result.value, 5)



    def test_khatar_does_not_leak_across_sharika(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "sharika \"inner\" do\n"
            "    khatar khasara -> qal \"inner handled\"\n"
            "nihaya\n"
            "khasara \"outer loss\"\n"
            "telos arbah 0\n"
            "nihaya\n"
        )
        result = run_source(source, "leak_sharika.nafs")
        self.assertEqual(result.status, "fault")
        self.assertEqual(result.fault_kind, "khasara")
        self.assertNotIn("inner handled", result.stdout)

    def test_khatar_marks_isolated_across_mashru_call(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "mashru helper() do\n"
            "    khatar khasara -> qal \"helper handled\"\n"
            "    telos arbah 0\n"
            "nihaya\n"
            "qal helper()\n"
            "khasara \"outer loss\"\n"
            "telos arbah 0\n"
            "nihaya\n"
        )
        result = run_source(source, "leak_mashru.nafs")
        self.assertEqual(result.status, "fault")
        self.assertEqual(result.fault_kind, "khasara")
        self.assertNotIn("helper handled", result.stdout)

if __name__ == "__main__":
    unittest.main()
