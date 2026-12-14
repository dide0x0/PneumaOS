import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from compiler import ast_nodes as ast  # noqa: E402
from compiler.parser import parse  # noqa: E402
from compiler.sema import SemanticError, analyze  # noqa: E402

EXAMPLES = ROOT / "examples"
CANONICAL = pathlib.Path(__file__).with_name("canonical.nafs")


def analyze_source(source: str):
    return analyze(parse(source, "test.nafs"))


class SemaTest(unittest.TestCase):
    def test_all_examples_analyze(self):
        for path in sorted(EXAMPLES.glob("*.nafs")):
            with self.subTest(path=path.name):
                analysis = analyze(parse(path.read_text(encoding="utf-8"), path.name))
                self.assertIsInstance(analysis, object)
                for ledger in analysis.ledgers.values():
                    self.assertIsNotNone(ledger.balanced)

    def test_canonical_analysis_facts(self):
        analysis = analyze(parse(CANONICAL.read_text(encoding="utf-8"), "canonical.nafs"))
        ledger = analysis.ledgers["d"]
        self.assertEqual((ledger.debit, ledger.credit, ledger.live), (32, 32, 0))
        self.assertTrue(ledger.balanced)
        self.assertFalse(ledger.dynamic)
        self.assertEqual(analysis.budgets["entry"], None)
        self.assertEqual(analysis.budgets["sharika"], 256)
        self.assertEqual(analysis.budgets["hisab"], 64)
        self.assertEqual(analysis.frames, ["ego", "superego", "id"])
        function = analysis.functions["hisab"]
        self.assertEqual(function.return_type, "int")
        self.assertEqual(list(function.params), ["x"])
        self.assertEqual(function.contracts, ("siyasa",))
        contract = analysis.contracts["siyasa"]
        self.assertEqual(contract.return_type, "int")
        self.assertEqual(contract.obligations, ("invariant",))
        frames = {site.op: site.frame for site in analysis.operators}
        self.assertEqual(frames[">"], "superego")
        self.assertEqual(frames["=="], "superego")

    def test_dynamic_ledger(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "kan n pathos int = 3\n"
            "kan daftar d : eidos do\n"
            "    istithmar hyle n -> d.debit\n"
            "    istithmar hyle n -> d.credit\n"
            "nihaya\n"
            "nihaya\n"
        )
        analysis = analyze_source(source)
        ledger = analysis.ledgers["d"]
        self.assertTrue(ledger.dynamic)
        self.assertIsNone(ledger.balanced)

    def test_loop_multiplication(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "kan i pathos int = 0\n"
            "kan daftar d : eidos do\n"
            "    ma_dama i < 3 kairos=3 do\n"
            "        istithmar hyle 2 -> d.debit\n"
            "        i ~= i + 1\n"
            "    nihaya\n"
            "    tasfiya(d)\n"
            "nihaya\n"
            "nihaya\n"
        )
        ledger = analyze_source(source).ledgers["d"]
        self.assertEqual((ledger.debit, ledger.credit, ledger.live), (6, 6, 0))

    def test_khaos_outside_id(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "kan x khaos int = khaos 1\n"
            "nihaya\n"
        )
        with self.assertRaises(SemanticError) as ctx:
            analyze_source(source)
        self.assertEqual(ctx.exception.code, "E_SEMA_KHAOS")

    def test_ananke_assignment(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "kan x ananke int = 1\n"
            "x = 2\n"
            "nihaya\n"
        )
        with self.assertRaises(SemanticError) as ctx:
            analyze_source(source)
        self.assertEqual(ctx.exception.code, "E_SEMA_ANANKE")

    def test_reassignment_requires_pathos(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "kan x int = 1\n"
            "x ~= 2\n"
            "nihaya\n"
        )
        with self.assertRaises(SemanticError) as ctx:
            analyze_source(source)
        self.assertEqual(ctx.exception.code, "E_SEMA_ANANKE")

    def test_unknown_ledger(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "istithmar hyle 3 -> d.debit\n"
            "nihaya\n"
        )
        with self.assertRaises(SemanticError) as ctx:
            analyze_source(source)
        self.assertEqual(ctx.exception.code, "E_SEMA_LEDGER")

    def test_unknown_contract(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "mashru f(muqawala nope) do\n"
            "    telos arbah 0\n"
            "nihaya\n"
            "nihaya\n"
        )
        with self.assertRaises(SemanticError) as ctx:
            analyze_source(source)
        self.assertEqual(ctx.exception.code, "E_SEMA_CONTRACT")

    def test_missing_return(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "muqawala c(ethos x: pathos int) telos arbah int do\n"
            "    aletheia x > 0\n"
            "nihaya\n"
            "mashru f(muqawala c) do\n"
            "    qal x\n"
            "nihaya\n"
            "nihaya\n"
        )
        with self.assertRaises(SemanticError) as ctx:
            analyze_source(source)
        self.assertEqual(ctx.exception.code, "E_SEMA_RETURN")

    def test_static_false_aletheia(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "aletheia batil\n"
            "nihaya\n"
        )
        with self.assertRaises(SemanticError) as ctx:
            analyze_source(source)
        self.assertEqual(ctx.exception.code, "E_SEMA_ALETHEIA")

    def test_duplicate_declaration(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "kan x int = 1\n"
            "kan x int = 2\n"
            "nihaya\n"
        )
        with self.assertRaises(SemanticError) as ctx:
            analyze_source(source)
        self.assertEqual(ctx.exception.code, "E_SEMA_DUPLICATE")

    def test_pathos_reassignment(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "kan x pathos int = 1\n"
            "x ~= x + 2\n"
            "aletheia x == 3\n"
            "nihaya\n"
        )
        analysis = analyze_source(source)
        self.assertIn("x", analysis.entry_scope.symbols)

    def test_operator_sites_record_frames(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "sir id\n"
            "qal 7 / 2\n"
            "sir superego\n"
            "qal 8 / 2\n"
            "sir ego\n"
            "nihaya\n"
        )
        analysis = analyze_source(source)
        divisions = [site for site in analysis.operators if site.op == "/"]
        self.assertEqual([site.frame for site in divisions], ["id", "superego"])


if __name__ == "__main__":
    unittest.main()
