import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from compiler import lexer  # noqa: E402


class LexerTest(unittest.TestCase):
    def test_alias_normalization_and_frame_hints(self):
        source = (
            "marhaban ana nura kaiva halok [ousia: mudir]\n"
            "siir id\n"
            "kan x pathos int = 1\n"
            "sir superego\n"
            "kan y ananke int = 2\n"
            "nihaya\n"
        )
        tokens = lexer.tokenize(source)
        words = [token.value for token in tokens if token.kind == "KEYWORD"]
        self.assertIn("marhabam", words)
        self.assertIn("sir", words)
        kan_tokens = [token for token in tokens if token.value == "kan"]
        self.assertEqual(kan_tokens[0].frame_hint, "id")
        self.assertEqual(kan_tokens[1].frame_hint, "superego")
        self.assertEqual(tokens[-1].kind, "EOF")

    def test_depth_and_bracket_tracking(self):
        tokens = lexer.tokenize("marhabam ana a kaiva halok [ousia: mudir]\nkan x int = (1 + 2)\nnihaya\n")
        open_paren = next(t for t in tokens if t.value == "(")
        close_paren = next(t for t in tokens if t.value == ")")
        self.assertEqual(open_paren.bracket_depth, 1)
        self.assertEqual(close_paren.bracket_depth, 0)
        nihaya = next(t for t in tokens if t.value == "nihaya")
        self.assertEqual(nihaya.depth, 0)

    def test_line_and_column_are_one_based(self):
        tokens = lexer.tokenize("marhabam ana a kaiva halok [ousia: mudir]\nqal 7\nnihaya\n")
        qal = next(t for t in tokens if t.value == "qal")
        number = next(t for t in tokens if t.kind == "INT")
        self.assertEqual((qal.line, qal.col), (2, 1))
        self.assertEqual((number.line, number.col), (2, 5))

    def test_comments_strings_and_numbers(self):
        tokens = lexer.tokenize(
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "-- comment\n"
            "qal \"a\\nb\", 'c', 0x10, 0b11, 1_000\n"
            "nihaya\n"
        )
        strings = [t.value for t in tokens if t.kind == "STRING"]
        ints = [t.value for t in tokens if t.kind == "INT"]
        self.assertEqual(strings, ["a\nb", "c"])
        self.assertEqual(ints, ["16", "3", "1000"])

    def test_unterminated_string(self):
        with self.assertRaises(lexer.LexError) as ctx:
            lexer.tokenize("marhabam ana a kaiva halok [ousia: mudir]\nqal \"oops\nnihaya\n")
        self.assertEqual(ctx.exception.code, "E_LEX_STRING")

    def test_unmatched_bracket(self):
        with self.assertRaises(lexer.LexError) as ctx:
            lexer.tokenize("marhabam ana a kaiva halok [ousia: mudir]\nqal )\nnihaya\n")
        self.assertEqual(ctx.exception.code, "E_LEX_BRACKET")

    def test_block_depth_error(self):
        with self.assertRaises(lexer.LexError) as ctx:
            lexer.tokenize("marhabam ana a kaiva halok [ousia: mudir]\nnihaya\nnihaya\n")
        self.assertEqual(ctx.exception.code, "E_LEX_DEPTH")

    def test_unknown_escape_and_character(self):
        with self.assertRaises(lexer.LexError) as ctx:
            lexer.tokenize("marhabam ana a kaiva halok [ousia: mudir]\nqal \"\\q\"\nnihaya\n")
        self.assertEqual(ctx.exception.code, "E_LEX_ESCAPE")
        with self.assertRaises(lexer.LexError) as ctx:
            lexer.tokenize("marhabam ana a kaiva halok [ousia: mudir]\nqal @\nnihaya\n")
        self.assertEqual(ctx.exception.code, "E_LEX_CHAR")


if __name__ == "__main__":
    unittest.main()
