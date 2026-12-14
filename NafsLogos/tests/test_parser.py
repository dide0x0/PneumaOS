import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from compiler import ast_nodes as ast  # noqa: E402
from compiler.parser import ParseError, parse  # noqa: E402

EXAMPLES = ROOT / "examples"
CANONICAL = pathlib.Path(__file__).with_name("canonical.nafs")


class ParserTest(unittest.TestCase):
    def test_all_examples_parse(self):
        for path in sorted(EXAMPLES.glob("*.nafs")):
            with self.subTest(path=path.name):
                program = parse(path.read_text(encoding="utf-8"), path.name)
                self.assertIsInstance(program, ast.Program)
                self.assertEqual(program.entry.ontology, "mudir")

    def test_canonical_program_parses(self):
        program = parse(CANONICAL.read_text(encoding="utf-8"), "canonical.nafs")
        kinds = {type(node).__name__ for node in ast.walk(program)}
        required = {
            "Program", "EntryRitual", "FrameShift", "Sharika", "Mashru",
            "Muqawala", "DaftarDecl", "StateBind", "LedgerOp", "ControlFlow",
            "ThymosLoop", "KhatarBlock", "TelosArbah", "AletheiaAssert",
            "BinaryExpr",
        }
        self.assertTrue(required.issubset(kinds), sorted(required - kinds))
        entry = program.entry
        sharika = next(node for node in entry.body if isinstance(node, ast.Sharika))
        self.assertEqual(sharika.name, "tijara")
        contract = next(node for node in sharika.body if isinstance(node, ast.Muqawala))
        self.assertEqual(contract.name, "siyasa")
        function = next(node for node in sharika.body if isinstance(node, ast.Mashru))
        self.assertEqual(function.contracts, ["siyasa"])
        loop = next(node for node in function.body if isinstance(node, ast.ThymosLoop))
        self.assertEqual(loop.kind, "ma_dama")
        self.assertIsInstance(loop.limit, ast.IntLit)
        self.assertEqual(loop.limit.value, 4)

    def test_unary_expression_node(self):
        program = parse(
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "sir id\n"
            "kan x khaos int = khaos -3\n"
            "nihaya\n"
        )
        unary = [node for node in ast.walk(program) if isinstance(node, ast.UnaryExpr)]
        self.assertEqual([node.op for node in unary], ["khaos", "-"])

    def test_named_arguments(self):
        program = parse(
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "qal f(x=1, y=2)\n"
            "nihaya\n"
        )
        call = program.entry.body[0].values[0]
        self.assertIsInstance(call, ast.Call)
        self.assertEqual([arg.name for arg in call.args], ["x", "y"])

    def test_colon_indented_block(self):
        program = parse(
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "iza_kan 1 > 0 :\n"
            "    qal 1\n"
            "ilda_kan :\n"
            "    qal 0\n"
            "nihaya\n",
            "colon.nafs",
        )
        control = program.entry.body[0]
        self.assertIsInstance(control, ast.ControlFlow)
        self.assertEqual(len(control.body), 1)
        self.assertEqual(len(control.orelse), 1)

    def test_error_entry(self):
        with self.assertRaises(ParseError) as ctx:
            parse("qal 1\n")
        self.assertEqual(ctx.exception.code, "E_PARSE_ENTRY")

    def test_error_unknown_frame(self):
        with self.assertRaises(ParseError) as ctx:
            parse("marhabam ana a kaiva halok [ousia: mudir]\nsir spirit\nnihaya\n")
        self.assertEqual(ctx.exception.code, "E_PARSE_FRAME")

    def test_error_ledger_target(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "kan daftar d : eidos do\n"
            "    istithmar hyle 3\n"
            "nihaya\n"
            "nihaya\n"
        )
        with self.assertRaises(ParseError) as ctx:
            parse(source)
        self.assertEqual(ctx.exception.code, "E_PARSE_LEDGER")

    def test_error_else_without_if(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "sharika \"x\" do\n"
            "    ilda_kan\n"
            "nihaya\n"
            "nihaya\n"
        )
        with self.assertRaises(ParseError) as ctx:
            parse(source)
        self.assertEqual(ctx.exception.code, "E_PARSE_ELSE")

    def test_error_trailing_token(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "nihaya\n"
            "qal 1\n"
        )
        with self.assertRaises(ParseError) as ctx:
            parse(source)
        self.assertEqual(ctx.exception.code, "E_PARSE_TRAILING")

    def test_error_block_missing_do(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "sharika \"x\"\n"
            "nihaya\n"
        )
        with self.assertRaises(ParseError) as ctx:
            parse(source)
        self.assertEqual(ctx.exception.code, "E_PARSE_BLOCK")


if __name__ == "__main__":
    unittest.main()
