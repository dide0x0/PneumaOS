import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from compiler import lexer  # noqa: E402
from compiler.codegen_c import CodegenError, generate_c  # noqa: E402
from compiler.parser import parse  # noqa: E402
from compiler.sema import SemanticError, analyze  # noqa: E402
from compiler.vm import run_source  # noqa: E402

HEADER = "marhabam ana dokimi kaiva halok [ousia: mudir]\n"
FOOTER = "telos arbah 0\nnihaya\n"


def program(body: str) -> str:
    return HEADER + body + FOOTER


def analysis_for(body: str):
    return analyze(parse(program(body), "inline.nafs"))


class ProsoponTest(unittest.TestCase):
    def test_type_aliases_normalize(self):
        tokens = lexer.tokenize("kan x arithmos = 1\n")
        idents = [token.value for token in tokens if token.kind == "IDENT"]
        self.assertIn("int", idents)
        self.assertNotIn("arithmos", idents)
        self.assertEqual(lexer.tokenize("kan y gramma = \"a\"\n")[2].value, "str")
        self.assertEqual(lexer.tokenize("kan z logismos = sahih\n")[2].value, "bool")

    def test_nomos_passes_and_fails(self):
        ok = run_source(program("kan x pathos int = 4\nnomos x > 2\n"))
        self.assertEqual(ok.status, "ok")
        failed = run_source(program("kan x pathos int = 1\nnomos x > 2, \"x too small\"\n"))
        self.assertEqual(failed.status, "fault")
        self.assertEqual(failed.fault_kind, "aporia")
        self.assertEqual(failed.fault_message, "x too small")

    def test_static_false_law_is_rejected(self):
        with self.assertRaises(SemanticError) as raised:
            analysis_for("nomos batil\n")
        self.assertEqual(raised.exception.code, "E_SEMA_NOMOS")

    def test_theoria_traces_values(self):
        result = run_source(program("kan x pathos int = 5\ntheoria x, \"probe\"\n"))
        self.assertEqual(result.status, "ok")
        self.assertIn("theoria 5", result.stdout)
        self.assertIn("theoria probe", result.stdout)

    def test_syllogismos_runs_first_true_branch(self):
        source = program(
            "kan x pathos int = 7\n"
            "syllogismos do\n"
            "    kategoria x > 10 do\n"
            "        qal \"deep\"\n"
            "    nihaya\n"
            "    kategoria x > 5 do\n"
            "        qal \"middle\"\n"
            "    nihaya\n"
            "    heteron do\n"
            "        qal \"shallow\"\n"
            "    nihaya\n"
            "nihaya\n"
        )
        result = run_source(source)
        self.assertEqual(result.status, "ok")
        self.assertIn("qal middle", result.stdout)
        self.assertNotIn("qal deep", result.stdout)
        self.assertNotIn("qal shallow", result.stdout)

    def test_syllogismos_else_branch(self):
        source = program(
            "kan x pathos int = 1\n"
            "syllogismos do\n"
            "    kategoria x > 10 do\n"
            "        qal \"deep\"\n"
            "    nihaya\n"
            "    heteron do\n"
            "        qal \"shallow\"\n"
            "    nihaya\n"
            "nihaya\n"
        )
        result = run_source(source)
        self.assertIn("qal shallow", result.stdout)

    def test_katharsis_settles_a_ledger(self):
        source = program(
            "sharika \"bayt\" do\n"
            "    raasmal 40\n"
            "    kan daftar d : eidos do\n"
            "        istithmar hyle 12 -> d.debit\n"
            "        katharsis d\n"
            "        qal d.balance\n"
            "    nihaya\n"
            "nihaya\n"
        )
        result = run_source(source)
        self.assertEqual(result.status, "ok")
        self.assertIn("ledger d katharsis debit=12 credit=12 live=0", result.stdout)
        self.assertIn("qal 0", result.stdout)

    def test_dialogos_reads_supplied_input(self):
        from compiler.bytecode import compile_bytecode
        from compiler.vm import VM

        source = program("kan ruh pathos gramma = \"\"\ndialogos ruh\nqal ruh\n")
        tree = parse(source, "inline.nafs")
        analysis = analyze(tree)
        machine = VM(compile_bytecode(analysis), analysis)
        machine.inputs = ["hello there"]
        result = machine.run()
        self.assertEqual(result.status, "ok")
        self.assertIn("dialogos ruh=hello there", result.stdout)
        self.assertIn("qal hello there", result.stdout)

    def test_dialogos_without_input_raises_aporia(self):
        result = run_source(program("kan ruh pathos gramma = \"\"\ndialogos ruh\n"))
        self.assertEqual(result.status, "fault")
        self.assertEqual(result.fault_kind, "aporia")

    def test_ontology_classes(self):
        analysis = analysis_for(
            "kan p dynamis = 3\n"
            "kan e energeia = 4\n"
            "kan s hypokeimenon = 5\n"
            "kan m morphe = 6\n"
        )
        self.assertIsNotNone(analysis)

    def test_energeia_needs_a_value(self):
        with self.assertRaises(SemanticError) as raised:
            analysis_for("kan e energeia\n")
        self.assertEqual(raised.exception.code, "E_SEMA_MORPHE")

    def test_energeia_cannot_be_assigned(self):
        with self.assertRaises(SemanticError) as raised:
            analysis_for("kan e energeia = 4\ne = 5\n")
        self.assertIn(raised.exception.code, {"E_SEMA_MORPHE", "E_SEMA_ANANKE"})

    def test_dynamis_must_be_numeric(self):
        with self.assertRaises(SemanticError) as raised:
            analysis_for("kan d dynamis gramma = \"x\"\n")
        self.assertEqual(raised.exception.code, "E_SEMA_DYNAMIS")

    def test_hypokeimenon_cannot_shadow_outer_state(self):
        source = (
            "sharika \"x\" do\n"
            "    kan base hypokeimenon = 1\n"
            "    sharika \"y\" do\n"
            "        kan base hypokeimenon = 2\n"
            "    nihaya\n"
            "nihaya\n"
        )
        with self.assertRaises(SemanticError) as raised:
            analysis_for(source)
        self.assertEqual(raised.exception.code, "E_SEMA_HYPOKEIMENON")

    def test_aporia_is_a_catchable_fault(self):
        source = program(
            "khatar aporia do\n"
            "    qal \"caught aporia\"\n"
            "nihaya\n"
            "aporia \"doubt\"\n"
        )
        result = run_source(source)
        self.assertEqual(result.status, "ok")
        self.assertIn("khatar aporia caught", result.stdout)

    def test_c_rejects_dialogos(self):
        analysis = analysis_for("kan ruh pathos gramma = \"\"\ndialogos ruh\n")
        with self.assertRaises(CodegenError):
            generate_c(analysis)

    def test_c_emits_aporia_and_syllogismos(self):
        analysis = analyze(parse(
            (ROOT / "examples" / "prosopon_law.nafs").read_text(encoding="utf-8"),
            "prosopon_law.nafs",
        ))
        source = generate_c(analysis)
        self.assertIn("NAFS_APORIA", source)
        self.assertIn("nafs_text(\"theoria \")", source)
        self.assertIn("} else if (", source)


if __name__ == "__main__":
    unittest.main()
