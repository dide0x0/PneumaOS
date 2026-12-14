from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

KEYWORDS = frozenset(
    {
        "marhabam", "ana", "kaiva", "halok", "nihaya", "do",
        "kan", "sir", "khazina", "daftar", "sharika", "tijara",
        "iza_kan", "ilda_kan", "ma_dama", "thymos", "telos", "arbah",
        "mashru", "muqawala", "raasmal", "istithmar", "tasfiya",
        "iflas", "khasara", "inqisam", "mudir", "khatar", "qal",
        "aletheia", "logos", "khaos", "ethos", "ousia", "hyle",
        "eidos", "pathos", "ananke", "kairos", "chronos",
        "entelecheia", "sahih", "batil", "true", "false",
        "nomos", "theoria", "dialogos", "katharsis", "syllogismos",
        "kategoria", "heteron", "aporia",
        "dynamis", "energeia", "hypokeimenon", "morphe",
    }
)

FRAMES = frozenset({"id", "ego", "superego"})
ONTOLOGIES = frozenset(
    {
        "ousia", "hyle", "eidos", "logos", "pathos", "ethos", "telos",
        "ananke", "kairos", "chronos", "entelecheia", "aletheia", "khaos",
        "dynamis", "energeia", "hypokeimenon", "morphe",
    }
)
FAULT_KINDS = frozenset({"iflas", "khasara", "inqisam", "aporia"})
TYPE_ALIASES = {
    "arithmos": "int",
    "arithmoi": "int",
    "gramma": "str",
    "grammata": "str",
    "logismos": "bool",
    "kenon": "void",
}

ALIASES = {
    "marhaban": "marhabam",
    "marhaba": "marhabam",
    "kaan": "kan",
    "siir": "sir",
    "khazinah": "khazina",
    "sharikah": "sharika",
    "tijarah": "tijara",
    "izakan": "iza_kan",
    "iza": "iza_kan",
    "illakan": "ilda_kan",
    "illa_kan": "ilda_kan",
    "madama": "ma_dama",
    "thumos": "thymos",
    "nihayah": "nihaya",
    "nihayya": "nihaya",
    "mashruu": "mashru",
    "mashrou": "mashru",
    "muqawalah": "muqawala",
    "muqawalla": "muqawala",
    "rasmal": "raasmal",
    "raasmaal": "raasmal",
    "istithimar": "istithmar",
    "istithmar": "istithmar",
    "tasfiyah": "tasfiya",
    "iflaas": "iflas",
    "khasarah": "khasara",
    "inqisaam": "inqisam",
    "khatr": "khatar",
    "qul": "qal",
    "kayros": "kairos",
    "khronos": "chronos",
    "entelekheia": "entelecheia",
    "entelechia": "entelecheia",
    "alethia": "aletheia",
    "anagke": "ananke",
    "anankhe": "ananke",
    "arbaah": "arbah",
    "mudeer": "mudir",
    "chaos": "khaos",
    "ethos_": "ethos",
    "sahih": "sahih",
    "morphe": "morphe",
    "morphai": "morphe",
    "dynamis": "dynamis",
    "dynameis": "dynamis",
    "energeia": "energeia",
    "energeiai": "energeia",
    "hypokeimenon": "hypokeimenon",
    "hypokeimenos": "hypokeimenon",
    "upokeimenon": "hypokeimenon",
    "nomoi": "nomos",
    "nomous": "nomos",
    "theoria": "theoria",
    "theoriai": "theoria",
    "dialogos": "dialogos",
    "dialogoi": "dialogos",
    "katharsis": "katharsis",
    "katharseis": "katharsis",
    "syllogismos": "syllogismos",
    "syllogismoi": "syllogismos",
    "kategoria": "kategoria",
    "kategoriai": "kategoria",
    "heteron": "heteron",
    "hetera": "heteron",
    "aporia": "aporia",
    "aporos": "aporia",
    "aletheia_": "aletheia",
    "entelecheiai": "entelecheia",
    **TYPE_ALIASES,
}

MULTI_OPS = ("~=", "->", "==", "!=", "<=", ">=", "&&", "||", "<<", ">>")
SINGLE_OPS = frozenset("+-*/<>!~")
PUNCT = frozenset("()[]{}:,.=;")


@dataclass(frozen=True, slots=True)
class Token:
    kind: str
    value: str
    line: int
    col: int
    index: int
    depth: int = 0
    bracket_depth: int = 0
    frame_hint: str = "ego"
    raw: str = ""

    @property
    def type(self) -> str:
        return self.kind

    def is_keyword(self, value: str) -> bool:
        return self.kind == "KEYWORD" and self.value == value

    def __str__(self) -> str:
        return f"{self.kind}({self.value!r})@{self.line}:{self.col}"


class LexError(Exception):
    def __init__(self, code: str, message: str, line: int, col: int):
        super().__init__(f"{code} {line}:{col} {message}")
        self.code = code
        self.message = message
        self.line = line
        self.col = col


def _normalize_word(word: str) -> str:
    folded = word.lower().replace("'", "_").replace("-", "_")
    folded = "_".join(part for part in folded.split("_") if part)
    return ALIASES.get(folded, folded)


def _digits_value(text: str, line: int, col: int) -> int:
    try:
        if text.startswith(("0x", "0X")):
            return int(text, 16)
        if text.startswith(("0b", "0B")):
            return int(text, 2)
        return int(text, 10)
    except ValueError as exc:
        raise LexError("E_LEX_NUMBER", f"invalid integer {text!r}", line, col) from exc


class Lexer:
    def __init__(self, source: str, filename: str = "<nafs>"):
        if source.startswith("\ufeff"):
            source = source[1:]
        self.source = source.replace("\r\n", "\n").replace("\r", "\n")
        self.filename = filename
        self.pos = 0
        self.line = 1
        self.col = 1
        self.depth = 0
        self.bracket_depth = 0
        self.frame = "ego"
        self.frame_stack: list[str] = []
        self.tokens: list[Token] = []
        self.index = 0
        self.entry_seen = False
        self._brackets: list[tuple[str, int, int]] = []

    def _peek(self, offset: int = 0) -> str:
        p = self.pos + offset
        return self.source[p] if p < len(self.source) else ""

    def _advance(self) -> str:
        ch = self._peek()
        if ch:
            self.pos += 1
            if ch == "\n":
                self.line += 1
                self.col = 1
            else:
                self.col += 1
        return ch

    def _emit(
        self,
        kind: str,
        value: str,
        line: int,
        col: int,
        raw: str | None = None,
    ) -> None:
        self.tokens.append(
            Token(
                kind=kind,
                value=value,
                line=line,
                col=col,
                index=self.index,
                depth=self.depth,
                bracket_depth=self.bracket_depth,
                frame_hint=self.frame,
                raw=value if raw is None else raw,
            )
        )
        self.index += 1

    def _error(self, code: str, message: str, line: int | None = None, col: int | None = None) -> None:
        raise LexError(code, message, self.line if line is None else line, self.col if col is None else col)

    def _on_word(self, word: str, raw: str, line: int, col: int) -> None:
        normalized = _normalize_word(word)
        is_keyword = normalized in KEYWORDS
        kind = "KEYWORD" if is_keyword else "IDENT"
        if is_keyword:
            if normalized == "marhabam" and not self.entry_seen:
                self.entry_seen = True
                self.frame_stack.append(self.frame)
                self.depth += 1
            elif normalized == "do":
                self.frame_stack.append(self.frame)
                self.depth += 1
            elif normalized == "nihaya":
                if self.depth <= 0:
                    self._error("E_LEX_DEPTH", "nihaya without open block", line, col)
                self.depth -= 1
                if self.frame_stack:
                    self.frame = self.frame_stack.pop()
        self._emit(kind, normalized, line, col, raw)
        if normalized == "sir":
            return
        if self.tokens and len(self.tokens) >= 2:
            prev = self.tokens[-2]
            if prev.kind == "KEYWORD" and prev.value == "sir":
                if normalized in FRAMES:
                    self.frame = normalized

    def _read_word(self) -> tuple[str, int, int]:
        line, col = self.line, self.col
        chars: list[str] = []
        while True:
            ch = self._peek()
            if not ch:
                break
            if ch.isalnum() or ch in "_'":
                chars.append(self._advance())
            elif ch == "-" and self._peek(1).isalpha() and chars:
                chars.append(self._advance())
            else:
                break
        if not chars:
            self._error("E_LEX_CHAR", f"unexpected character {self._peek()!r}")
        return "".join(chars), line, col

    def _read_number(self) -> tuple[str, int, int]:
        line, col = self.line, self.col
        chars: list[str] = []
        if self._peek() == "0" and self._peek(1) in "xXbB":
            chars.append(self._advance())
            chars.append(self._advance())
            while self._peek() and (self._peek().isalnum() or self._peek() == "_"):
                chars.append(self._advance())
        else:
            while self._peek().isdigit() or self._peek() == "_":
                chars.append(self._advance())
        return "".join(chars), line, col

    def _read_string(self) -> tuple[str, str, int, int]:
        line, col = self.line, self.col
        quote = self._advance()
        raw: list[str] = [quote]
        value: list[str] = []
        escapes = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "'": "'", "\\": "\\"}
        while True:
            ch = self._peek()
            if not ch:
                self._error("E_LEX_STRING", "unterminated string", line, col)
            if ch == "\n":
                self._error("E_LEX_STRING", "newline inside string", line, col)
            self._advance()
            raw.append(ch)
            if ch == quote:
                break
            if ch == "\\":
                esc = self._advance()
                raw.append(esc)
                if esc not in escapes:
                    self._error("E_LEX_ESCAPE", f"unknown escape \\{esc}", self.line, self.col - 1)
                value.append(escapes[esc])
            else:
                value.append(ch)
        return "".join(value), "".join(raw), line, col

    def _skip_comment(self) -> bool:
        if self._peek() == "-" and self._peek(1) == "-":
            while self._peek() and self._peek() != "\n":
                self._advance()
            return True
        return False

    def scan(self) -> list[Token]:
        while self.pos < len(self.source):
            ch = self._peek()
            if ch in " \t\f\v":
                self._advance()
                continue
            if ch == "\n":
                line, col = self.line, self.col
                self._advance()
                self._emit("NEWLINE", "\n", line, col)
                continue
            if self._skip_comment():
                continue
            if ch.isalpha() or ch == "_":
                word, line, col = self._read_word()
                self._on_word(word, word, line, col)
                continue
            if ch.isdigit():
                text, line, col = self._read_number()
                self._emit("INT", str(_digits_value(text, line, col)), line, col, text)
                continue
            if ch in "\"'":
                value, raw, line, col = self._read_string()
                self._emit("STRING", value, line, col, raw)
                continue
            if ch in "([{":
                line, col = self.line, self.col
                self._advance()
                self._brackets.append((ch, line, col))
                self.bracket_depth += 1
                self._emit("PUNCT", ch, line, col)
                continue
            if ch in ")]}":
                line, col = self.line, self.col
                opening = {")": "(", "]": "[", "}": "{"}[ch]
                if not self._brackets:
                    self._error("E_LEX_BRACKET", f"unmatched {ch}", line, col)
                opener, oline, ocol = self._brackets.pop()
                if opener != opening:
                    self._error("E_LEX_BRACKET", f"{ch} closes {opener} from {oline}:{ocol}", line, col)
                self._advance()
                self.bracket_depth -= 1
                self._emit("PUNCT", ch, line, col)
                continue
            matched = None
            for op in MULTI_OPS:
                if self.source.startswith(op, self.pos):
                    matched = op
                    break
            if matched:
                line, col = self.line, self.col
                for _ in matched:
                    self._advance()
                self._emit("OP", matched, line, col)
                continue
            if ch in SINGLE_OPS:
                line, col = self.line, self.col
                self._advance()
                self._emit("OP", ch, line, col)
                continue
            if ch in PUNCT:
                line, col = self.line, self.col
                self._advance()
                self._emit("PUNCT", ch, line, col)
                continue
            self._error("E_LEX_CHAR", f"unexpected character {ch!r}")
        if self._brackets:
            opener, line, col = self._brackets[-1]
            self._error("E_LEX_BRACKET", f"unclosed {opener}", line, col)
        if self.depth != 0:
            self._error("E_LEX_DEPTH", "unclosed block at end of input", self.line, self.col)
        self._emit("EOF", "", self.line, self.col)
        return self.tokens


def tokenize(source: str, filename: str = "<nafs>") -> list[Token]:
    return Lexer(source, filename).scan()


def significant(tokens: Iterable[Token]) -> list[Token]:
    return [t for t in tokens if t.kind not in {"NEWLINE"}]
