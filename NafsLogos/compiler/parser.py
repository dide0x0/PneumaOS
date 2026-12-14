from __future__ import annotations

from dataclasses import dataclass, field

from .ast_nodes import (
    AletheiaAssert,
    Argument,
    Assignment,
    BinaryExpr,
    BoolLit,
    Call,
    ControlFlow,
    DaftarDecl,
    DialogosRead,
    EntryRitual,
    Expr,
    ExprStmt,
    FaultRaise,
    FieldAccess,
    FrameShift,
    IntLit,
    Katharsis,
    KhatarBlock,
    LedgerOp,
    Mashru,
    Muqawala,
    Name,
    NomosLaw,
    Param,
    Program,
    RaasmalDecl,
    Say,
    Sharika,
    StateBind,
    Stmt,
    StringLit,
    Syllogismos,
    SyllogismosBranch,
    TelosArbah,
    TheoriaTrace,
    TijaraBlock,
    ThymosLoop,
    UnaryExpr,
)
from .lexer import FAULT_KINDS, FRAMES, ONTOLOGIES, LexError, Token, tokenize

PRECEDENCE = {
    "->": 1,
    "||": 2,
    "&&": 3,
    "==": 4,
    "!=": 4,
    "~=": 4,
    "<": 5,
    "<=": 5,
    ">": 5,
    ">=": 5,
    "+": 6,
    "-": 6,
    "*": 7,
    "/": 7,
}

NAME_KEYWORDS = ONTOLOGIES | FAULT_KINDS | {"mudir"}


class ParseError(Exception):
    def __init__(self, code: str, message: str, line: int, col: int):
        super().__init__(f"{code} {line}:{col} {message}")
        self.code = code
        self.message = message
        self.line = line
        self.col = col


@dataclass
class ParseContext:
    kind: str
    frame: str
    sharika: str | None = None
    mashru: str | None = None
    ontologies: tuple[str, ...] = ()
    ledgers: dict[str, str] = field(default_factory=dict)


class Parser:
    def __init__(self, tokens: list[Token], filename: str = "<nafs>"):
        self.tokens = tokens
        self.filename = filename
        self.pos = 0
        self.contexts: list[ParseContext] = []
        self.contracts: dict[str, Muqawala] = {}
        self.functions: dict[str, Mashru] = {}

    @property
    def current(self) -> Token:
        return self.tokens[self.pos]

    def peek(self, offset: int = 1) -> Token:
        idx = min(self.pos + offset, len(self.tokens) - 1)
        return self.tokens[idx]

    def advance(self) -> Token:
        tok = self.current
        if self.pos < len(self.tokens) - 1:
            self.pos += 1
        return tok

    def _error(self, code: str, message: str, tok: Token | None = None) -> None:
        t = self.current if tok is None else tok
        raise ParseError(code, message, t.line, t.col)

    def _skip_newlines(self) -> None:
        while self.current.kind == "NEWLINE":
            self.advance()

    def _skip_separators(self) -> None:
        while self.current.kind == "NEWLINE" or (
            self.current.kind == "PUNCT" and self.current.value == ";"
        ):
            self.advance()

    def _at_keyword(self, value: str) -> bool:
        return self.current.kind == "KEYWORD" and self.current.value == value

    def _match_keyword(self, value: str) -> Token | None:
        if self._at_keyword(value):
            return self.advance()
        return None

    def _expect_keyword(self, value: str, code: str = "E_PARSE_EXPECTED") -> Token:
        if not self._at_keyword(value):
            self._error(code, f"expected {value!r}, found {self.current.raw or self.current.value!r}")
        return self.advance()

    def _at_value(self, value: str) -> bool:
        return self.current.value == value and self.current.kind in {"PUNCT", "OP"}

    def _match_value(self, value: str) -> Token | None:
        if self._at_value(value):
            return self.advance()
        return None

    def _expect_value(self, value: str, code: str = "E_PARSE_EXPECTED") -> Token:
        if not self._at_value(value):
            self._error(code, f"expected {value!r}, found {self.current.value!r}")
        return self.advance()

    def _expect_name(self, code: str = "E_PARSE_NAME") -> tuple[str, Token]:
        tok = self.current
        if tok.kind == "IDENT" or (tok.kind == "KEYWORD" and tok.value in NAME_KEYWORDS):
            self.advance()
            return tok.value, tok
        if tok.kind == "STRING" and tok.value:
            self.advance()
            return tok.value, tok
        self._error(code, f"expected name, found {tok.raw or tok.value!r}", tok)
        raise AssertionError

    def _is_name(self, offset: int = 0) -> bool:
        tok = self.current if offset == 0 else self.peek(offset)
        return tok.kind == "IDENT" or (tok.kind == "KEYWORD" and tok.value in NAME_KEYWORDS)

    def _push(self, kind: str, **changes: object) -> None:
        parent = self.contexts[-1]
        ctx = ParseContext(
            kind=kind,
            frame=parent.frame,
            sharika=parent.sharika,
            mashru=parent.mashru,
            ontologies=parent.ontologies,
            ledgers=dict(parent.ledgers),
        )
        for key, value in changes.items():
            setattr(ctx, key, value)
        self.contexts.append(ctx)

    def _pop(self, kind: str) -> None:
        if len(self.contexts) <= 1 or self.contexts[-1].kind != kind:
            self._error("E_PARSE_CONTEXT", f"context mismatch closing {kind}")
        self.contexts.pop()

    def _active(self) -> ParseContext:
        return self.contexts[-1]

    def parse(self) -> Program:
        self._skip_separators()
        if not self._at_keyword("marhabam"):
            self._error("E_PARSE_ENTRY", "program must begin with the entry ritual")
        start = self.current
        self.contexts.append(ParseContext(kind="entry", frame="ego"))
        entry = self._parse_entry()
        self._skip_separators()
        if self.current.kind != "EOF":
            self._error("E_PARSE_TRAILING", f"trailing token {self.current.value!r}")
        return Program(entry=entry, filename=self.filename, line=start.line, col=start.col)

    def _parse_entry(self) -> EntryRitual:
        start = self._expect_keyword("marhabam", "E_PARSE_ENTRY")
        self._expect_keyword("ana")
        name, _ = self._expect_name()
        self._expect_keyword("kaiva")
        self._expect_keyword("halok")
        self._expect_value("[", "E_PARSE_ENTRY")
        ontology = "ousia"
        if self._at_keyword("ousia"):
            self.advance()
            self._expect_value(":")
            ontology, _ = self._expect_name()
        else:
            ontology, _ = self._expect_name()
        self._expect_value("]", "E_PARSE_ENTRY")
        if ontology != "mudir":
            self._error("E_PARSE_ENTRY", "entry ritual must bind ousia: mudir")
        body: list[Stmt] = []
        self._skip_separators()
        while not self._at_keyword("nihaya"):
            if self.current.kind == "EOF":
                self._error("E_PARSE_ENTRY_END", "entry ritual lacks nihaya")
            body.append(self._parse_statement())
            self._skip_separators()
        self._expect_keyword("nihaya")
        return EntryRitual(name=name, ontology=ontology, body=body, line=start.line, col=start.col)

    def _parse_statement(self, inline: bool = False) -> Stmt:
        tok = self.current
        if tok.kind == "KEYWORD":
            handler = getattr(self, f"_parse_{tok.value}", None)
            if handler is not None:
                return handler()
            if tok.value in {"true", "false", "sahih", "batil", "logos", "ananke", "khaos"}:
                expr = self._parse_expression()
                return ExprStmt(value=expr, line=tok.line, col=tok.col)
        if tok.kind == "IDENT" and self.peek().value in {"=", "~="}:
            return self._parse_assignment()
        if tok.kind in {"IDENT", "INT", "STRING"} or tok.kind == "PUNCT" and tok.value == "(":
            expr = self._parse_expression()
            return ExprStmt(value=expr, line=tok.line, col=tok.col)
        self._error("E_PARSE_STATEMENT", f"unexpected token {tok.raw or tok.value!r}")

    def _parse_sir(self) -> FrameShift:
        start = self.advance()
        if not self._is_name():
            self._error("E_PARSE_FRAME", "sir requires id, ego, or superego")
        target, _ = self._expect_name()
        if target not in FRAMES:
            self._error("E_PARSE_FRAME", f"unknown psychological frame {target!r}", start)
        self._active().frame = target
        kairos: Expr | None = None
        if self._at_keyword("kairos"):
            self.advance()
            self._expect_value("=")
            kairos = self._parse_expression(3)
        return FrameShift(target=target, kairos=kairos, line=start.line, col=start.col)

    def _parse_sharika(self) -> Sharika:
        start = self.advance()
        name, _ = self._expect_name()
        self._expect_keyword("do", "E_PARSE_BLOCK")
        self._push("sharika", sharika=name)
        body = self._parse_statements_to_nihaya()
        self._pop("sharika")
        return Sharika(name=name, body=body, line=start.line, col=start.col)

    def _parse_daftar(self) -> DaftarDecl:
        start = self.advance()
        name, _ = self._expect_name()
        ontology = "eidos"
        if self._match_value(":"):
            ontology, _ = self._expect_name()
        elif self._is_name():
            ontology, _ = self._expect_name()
        self._active().ledgers[name] = ontology
        self._expect_keyword("do", "E_PARSE_BLOCK")
        self._push("daftar", ledgers=self._active().ledgers)
        body = self._parse_statements_to_nihaya()
        self._pop("daftar")
        return DaftarDecl(name=name, ontology=ontology, body=body, line=start.line, col=start.col)

    def _parse_kan(self) -> Stmt:
        start = self.advance()
        if self._at_keyword("daftar"):
            self.advance()
            name, _ = self._expect_name()
            ontology = "eidos"
            if self._match_value(":"):
                ontology, _ = self._expect_name()
            elif self._is_name():
                ontology, _ = self._expect_name()
            self._active().ledgers[name] = ontology
            self._expect_keyword("do", "E_PARSE_BLOCK")
            self._push("daftar", ledgers=self._active().ledgers)
            body = self._parse_statements_to_nihaya()
            self._pop("daftar")
            return DaftarDecl(name=name, ontology=ontology, body=body, line=start.line, col=start.col)
        return self._parse_state_bind(start, persistent=False)

    def _parse_khazina(self) -> StateBind:
        start = self.advance()
        return self._parse_state_bind(start, persistent=True)

    def _parse_state_bind(self, start: Token, persistent: bool) -> StateBind:
        name, _ = self._expect_name()
        ontology: str | None = None
        type_name: str | None = None
        self._match_value(":")
        if self.current.kind == "KEYWORD" and self.current.value in ONTOLOGIES:
            ontology = self.advance().value
        if self._is_name() and not self._at_value("="):
            type_name, _ = self._expect_name()
        value: Expr | None = None
        if self._match_value("="):
            value = self._parse_expression()
        mutable = not (persistent or ontology == "ananke")
        return StateBind(
            name=name,
            ontology=ontology,
            type_name=type_name,
            value=value,
            mutable=mutable,
            persistent=persistent,
            line=start.line,
            col=start.col,
        )

    def _parse_assignment(self) -> Assignment:
        start = self.advance()
        op = self.advance().value
        value = self._parse_expression()
        return Assignment(target=start.value, op=op, value=value, line=start.line, col=start.col)

    def _parse_raasmal(self) -> RaasmalDecl:
        start = self.advance()
        amount = self._parse_expression()
        return RaasmalDecl(amount=amount, line=start.line, col=start.col)

    def _parse_istithmar(self) -> LedgerOp:
        start = self.advance()
        ontology: str | None = None
        amount: Expr
        ledger: str
        field_name = "debit"
        if self._match_value("("):
            if self.current.kind == "KEYWORD" and self.current.value in ONTOLOGIES:
                ontology = self.advance().value
            amount = self._parse_expression()
            if self._match_value(","):
                self._match_keyword("daftar")
                ledger, _ = self._expect_name()
            else:
                self._error("E_PARSE_LEDGER", "istithmar requires daftar ledger")
            self._expect_value(")")
        else:
            if self.current.kind == "KEYWORD" and self.current.value in ONTOLOGIES:
                ontology = self.advance().value
            amount = self._parse_expression(2)
            if self._match_value("->"):
                target = self.advance()
                if target.kind not in {"IDENT", "KEYWORD"}:
                    self._error("E_PARSE_LEDGER", "ledger target must be name.field", target)
                ledger = target.value
                self._expect_value(".")
                field_tok = self.advance()
                field_name = field_tok.value
            elif self._match_value(","):
                self._match_keyword("daftar")
                ledger, _ = self._expect_name()
            else:
                self._error("E_PARSE_LEDGER", "istithmar requires -> ledger.debit or -> ledger.credit")
        if field_name not in {"debit", "credit"}:
            self._error("E_PARSE_LEDGER", f"unknown ledger field {field_name!r}", start)
        return LedgerOp(
            direction="istithmar",
            ledger=ledger,
            field_name=field_name,
            amount=amount,
            ontology=ontology,
            line=start.line,
            col=start.col,
        )

    def _parse_tasfiya(self) -> LedgerOp:
        start = self.advance()
        pointer: str | None = None
        ledger: str
        if self._match_value("("):
            first = self.advance()
            if first.kind not in {"IDENT", "KEYWORD"}:
                self._error("E_PARSE_LEDGER", "tasfiya target must be a name", first)
            if self._match_value(","):
                self._match_keyword("daftar")
                pointer = first.value
                ledger, _ = self._expect_name()
            else:
                ledger = first.value
            self._expect_value(")")
        else:
            ledger, _ = self._expect_name()
        return LedgerOp(
            direction="tasfiya",
            ledger=ledger,
            field_name="credit",
            amount=None,
            pointer=pointer,
            line=start.line,
            col=start.col,
        )

    def _parse_iza_kan(self) -> ControlFlow:
        start = self.advance()
        condition = self._parse_expression()
        header_col = start.col
        body: list[Stmt]
        if self._match_keyword("do"):
            self._push("if")
            body = self._parse_statements_to_nihaya()
            self._pop("if")
        else:
            self._expect_value(":", "E_PARSE_BLOCK")
            self._push("if")
            body = self._parse_indented_until(header_col, {"ilda_kan"})
            self._pop("if")
        orelse: list[Stmt] | None = None
        if self._at_keyword("ilda_kan"):
            self.advance()
            if self._match_keyword("do"):
                self._push("else")
                orelse = self._parse_statements_to_nihaya()
                self._pop("else")
            else:
                self._expect_value(":", "E_PARSE_BLOCK")
                self._push("else")
                orelse = self._parse_indented_until(header_col, set())
                self._pop("else")
        return ControlFlow(
            kind="iza_kan",
            condition=condition,
            body=body,
            orelse=orelse,
            line=start.line,
            col=start.col,
        )

    def _parse_ma_dama(self) -> ThymosLoop:
        start = self.advance()
        condition = self._parse_expression()
        return self._finish_loop(start, "ma_dama", condition, header_col=start.col)

    def _parse_thymos(self) -> ThymosLoop:
        start = self.advance()
        condition = self._parse_expression()
        return self._finish_loop(start, "thymos", condition, header_col=start.col)

    def _finish_loop(self, start: Token, kind: str, condition: Expr, header_col: int) -> ThymosLoop:
        self._match_value(",")
        self._expect_keyword("kairos", "E_PARSE_KAIROS")
        self._expect_value("=", "E_PARSE_KAIROS")
        limit = self._parse_expression(3)
        if self._match_keyword("do"):
            self._push(kind)
            body = self._parse_statements_to_nihaya()
            self._pop(kind)
        else:
            self._expect_value(":", "E_PARSE_BLOCK")
            self._push(kind)
            body = self._parse_indented_until(header_col, set())
            self._pop(kind)
        return ThymosLoop(
            kind=kind,
            condition=condition,
            limit=limit,
            body=body,
            line=start.line,
            col=start.col,
        )

    def _parse_khatar(self) -> KhatarBlock:
        start = self.advance()
        fault_kind: str | None = None
        if self.current.kind == "KEYWORD" and self.current.value in FAULT_KINDS:
            fault_kind = self.advance().value
        body: list[Stmt] = []
        if self._match_keyword("do"):
            self._push("khatar")
            body = self._parse_statements_to_nihaya()
            self._pop("khatar")
        else:
            self._match_value("->")
            if self.current.kind != "NEWLINE" and self.current.kind != "EOF":
                body.append(self._parse_statement(inline=True))
                while self._match_value(";"):
                    if self.current.kind in {"NEWLINE", "EOF"}:
                        break
                    body.append(self._parse_statement(inline=True))
        return KhatarBlock(fault_kind=fault_kind, body=body, line=start.line, col=start.col)

    def _parse_telos(self) -> TelosArbah:
        start = self.advance()
        self._expect_keyword("arbah", "E_PARSE_TELOS")
        value = self._parse_expression()
        return TelosArbah(value=value, line=start.line, col=start.col)

    def _parse_aletheia(self) -> AletheiaAssert:
        start = self.advance()
        condition = self._parse_expression()
        return AletheiaAssert(condition=condition, line=start.line, col=start.col)

    def _parse_qal(self) -> Say:
        start = self.advance()
        values = [self._parse_expression()]
        while self._match_value(","):
            values.append(self._parse_expression())
        return Say(values=values, line=start.line, col=start.col)

    def _parse_iflas(self) -> FaultRaise:
        start = self.advance()
        return FaultRaise(kind="iflas", line=start.line, col=start.col)

    def _parse_khasara(self) -> FaultRaise:
        start = self.advance()
        message = ""
        if self.current.kind == "STRING":
            message = self.advance().value
        return FaultRaise(kind="khasara", message=message, line=start.line, col=start.col)

    def _parse_aporia(self) -> FaultRaise:
        start = self.advance()
        message = ""
        if self.current.kind == "STRING":
            message = self.advance().value
        return FaultRaise(kind="aporia", message=message, line=start.line, col=start.col)

    def _parse_nomos(self) -> NomosLaw:
        start = self.advance()
        condition = self._parse_expression()
        message = ""
        if self._match_value(","):
            if self.current.kind != "STRING":
                self._error("E_PARSE_NOMOS", "nomos message must be a string")
            message = self.advance().value
        return NomosLaw(condition=condition, message=message, line=start.line, col=start.col)

    def _parse_theoria(self) -> TheoriaTrace:
        start = self.advance()
        values = [self._parse_expression()]
        while self._match_value(","):
            values.append(self._parse_expression())
        return TheoriaTrace(values=values, line=start.line, col=start.col)

    def _parse_dialogos(self) -> DialogosRead:
        start = self.advance()
        self._match_value("(")
        target, _ = self._expect_name()
        self._match_value(")")
        return DialogosRead(target=target, line=start.line, col=start.col)

    def _parse_katharsis(self) -> Katharsis:
        start = self.advance()
        self._match_value("(")
        ledger, _ = self._expect_name()
        self._match_value(")")
        return Katharsis(ledger=ledger, line=start.line, col=start.col)

    def _parse_syllogismos(self) -> Syllogismos:
        start = self.advance()
        self._expect_keyword("do", "E_PARSE_SYLLOGISMOS")
        self._push("syllogismos")
        branches: list[SyllogismosBranch] = []
        self._skip_separators()
        while self._at_keyword("kategoria"):
            head = self.advance()
            condition = self._parse_expression()
            self._expect_keyword("do", "E_PARSE_SYLLOGISMOS")
            self._push("kategoria")
            body = self._parse_statements_to_nihaya()
            self._pop("kategoria")
            branches.append(
                SyllogismosBranch(
                    condition=condition,
                    body=body,
                    line=head.line,
                    col=head.col,
                )
            )
            self._skip_separators()
        if not branches:
            self._error("E_PARSE_SYLLOGISMOS", "syllogismos needs at least one kategoria branch", start)
        orelse: list[Stmt] | None = None
        if self._at_keyword("heteron"):
            self.advance()
            self._expect_keyword("do", "E_PARSE_SYLLOGISMOS")
            self._push("heteron")
            orelse = self._parse_statements_to_nihaya()
            self._pop("heteron")
            self._skip_separators()
        self._expect_keyword("nihaya", "E_PARSE_SYLLOGISMOS")
        self._pop("syllogismos")
        return Syllogismos(
            branches=branches,
            orelse=orelse,
            line=start.line,
            col=start.col,
        )

    def _parse_inqisam(self) -> FaultRaise:
        start = self.advance()
        message = ""
        if self.current.kind == "STRING":
            message = self.advance().value
        return FaultRaise(kind="inqisam", message=message, line=start.line, col=start.col)

    def _parse_tijara(self) -> TijaraBlock:
        start = self.advance()
        amount: Expr | None = None
        if not (self._at_keyword("do") or self._at_value(":")):
            amount = self._parse_expression()
        if self._match_keyword("do"):
            self._push("tijara")
            body = self._parse_statements_to_nihaya()
            self._pop("tijara")
        else:
            self._expect_value(":", "E_PARSE_BLOCK")
            self._push("tijara")
            body = self._parse_indented_until(start.col, set())
            self._pop("tijara")
        return TijaraBlock(amount=amount, body=body, line=start.line, col=start.col)

    def _parse_muqawala(self) -> Muqawala:
        start = self.advance()
        name, _ = self._expect_name()
        params = self._parse_params()
        self._expect_keyword("telos", "E_PARSE_CONTRACT")
        self._expect_keyword("arbah", "E_PARSE_CONTRACT")
        return_type, _ = self._expect_name()
        self._expect_keyword("do", "E_PARSE_CONTRACT")
        self._push("muqawala")
        body = self._parse_statements_to_nihaya()
        self._pop("muqawala")
        node = Muqawala(
            name=name,
            params=params,
            return_type=return_type,
            body=body,
            line=start.line,
            col=start.col,
        )
        self.contracts[name] = node
        return node

    def _parse_params(self) -> list[Param]:
        self._expect_value("(")
        params: list[Param] = []
        self._skip_newlines()
        if self._match_value(")"):
            return params
        while True:
            self._skip_newlines()
            self._match_keyword("ethos")
            name, tok = self._expect_name()
            ontology: str | None = None
            type_name: str | None = None
            if self._match_value(":"):
                if self.current.kind == "KEYWORD" and self.current.value in ONTOLOGIES:
                    ontology = self.advance().value
                type_name, _ = self._expect_name()
            else:
                if self.current.kind == "KEYWORD" and self.current.value in ONTOLOGIES:
                    ontology = self.advance().value
                if self._is_name() and self.current.value != "ethos":
                    type_name, _ = self._expect_name()
            params.append(Param(name=name, ontology=ontology, type_name=type_name, line=tok.line, col=tok.col))
            self._skip_newlines()
            if self._match_value(")"):
                break
            self._expect_value(",")
        return params

    def _parse_mashru(self) -> Mashru:
        start = self.advance()
        name, _ = self._expect_name()
        contracts: list[str] = []
        self._expect_value("(")
        self._skip_newlines()
        if not self._at_value(")"):
            while True:
                self._match_keyword("muqawala")
                contract, _ = self._expect_name()
                contracts.append(contract)
                self._skip_newlines()
                if not self._match_value(","):
                    break
                self._skip_newlines()
        self._expect_value(")")
        self._expect_keyword("do", "E_PARSE_BLOCK")
        self._push("mashru", mashru=name)
        body = self._parse_statements_to_nihaya()
        self._pop("mashru")
        node = Mashru(name=name, contracts=contracts, body=body, line=start.line, col=start.col)
        self.functions[name] = node
        return node

    def _parse_statements_to_nihaya(self) -> list[Stmt]:
        body: list[Stmt] = []
        self._skip_separators()
        while not self._at_keyword("nihaya"):
            if self.current.kind == "EOF":
                self._error("E_PARSE_BLOCK_END", "block lacks nihaya")
            if self._at_keyword("ilda_kan"):
                self._error("E_PARSE_ELSE", "ilda_kan without matching iza_kan")
            body.append(self._parse_statement())
            self._skip_separators()
        self._expect_keyword("nihaya")
        return body

    def _parse_indented_until(self, header_col: int, stop: set[str]) -> list[Stmt]:
        body: list[Stmt] = []
        self._skip_separators()
        while True:
            tok = self.current
            if tok.kind == "EOF":
                self._error("E_PARSE_BLOCK_END", "indented block reaches end of input")
            if tok.kind == "KEYWORD" and tok.value == "nihaya":
                break
            if tok.kind == "KEYWORD" and tok.value in stop:
                break
            if tok.kind != "NEWLINE" and tok.col <= header_col:
                break
            body.append(self._parse_statement())
            self._skip_separators()
        return body

    def _parse_expression(self, min_prec: int = 1) -> Expr:
        left = self._parse_unary()
        while True:
            tok = self.current
            op = tok.value
            if tok.kind != "OP" or op not in PRECEDENCE:
                break
            prec = PRECEDENCE[op]
            if prec < min_prec:
                break
            self.advance()
            right = self._parse_expression(prec + 1)
            left = BinaryExpr(op=op, left=left, right=right, line=tok.line, col=tok.col)
        return left

    def _parse_unary(self) -> Expr:
        tok = self.current
        if tok.kind == "OP" and tok.value in {"-", "!", "~"}:
            self.advance()
            operand = self._parse_unary()
            return UnaryExpr(op=tok.value, operand=operand, line=tok.line, col=tok.col)
        if tok.kind == "KEYWORD" and tok.value == "khaos":
            self.advance()
            operand = self._parse_unary()
            return UnaryExpr(op="khaos", operand=operand, line=tok.line, col=tok.col)
        return self._parse_postfix()

    def _parse_postfix(self) -> Expr:
        expr = self._parse_primary()
        while True:
            if self._match_value("."):
                field_tok = self.advance()
                if field_tok.kind not in {"IDENT", "KEYWORD"}:
                    self._error("E_PARSE_FIELD", "expected field name", field_tok)
                expr = FieldAccess(base=expr, field_name=field_tok.value, line=field_tok.line, col=field_tok.col)
            elif self._match_value("("):
                if not isinstance(expr, Name):
                    self._error("E_PARSE_CALL", "call target must be a name")
                args = self._parse_arguments_after_open()
                expr = Call(callee=expr.value, args=args, line=expr.line, col=expr.col)
            else:
                break
        return expr

    def _parse_arguments_after_open(self) -> list[Argument]:
        args: list[Argument] = []
        self._skip_newlines()
        if self._match_value(")"):
            return args
        while True:
            self._skip_newlines()
            name: str | None = None
            if (
                self.current.kind in {"IDENT", "KEYWORD"}
                and self.peek().value == "="
                and self.peek().kind in {"PUNCT", "OP"}
            ):
                name = self.advance().value
                self.advance()
            value = self._parse_expression()
            args.append(Argument(name=name, value=value, line=value.line, col=value.col))
            self._skip_newlines()
            if self._match_value(")"):
                break
            self._expect_value(",")
        return args

    def _parse_primary(self) -> Expr:
        tok = self.current
        if tok.kind == "INT":
            self.advance()
            return IntLit(value=int(tok.value), line=tok.line, col=tok.col)
        if tok.kind == "STRING":
            self.advance()
            return StringLit(value=tok.value, line=tok.line, col=tok.col)
        if tok.kind == "KEYWORD" and tok.value in {"true", "sahih"}:
            self.advance()
            return BoolLit(value=True, line=tok.line, col=tok.col)
        if tok.kind == "KEYWORD" and tok.value in {"false", "batil"}:
            self.advance()
            return BoolLit(value=False, line=tok.line, col=tok.col)
        if tok.kind == "IDENT" or (tok.kind == "KEYWORD" and tok.value in NAME_KEYWORDS):
            self.advance()
            return Name(value=tok.value, line=tok.line, col=tok.col)
        if self._match_value("("):
            expr = self._parse_expression()
            self._expect_value(")")
            return expr
        self._error("E_PARSE_EXPR", f"expected expression, found {tok.raw or tok.value!r}", tok)
        raise AssertionError


def parse(source: str, filename: str = "<nafs>") -> Program:
    try:
        tokens = tokenize(source, filename)
    except LexError:
        raise
    return Parser(tokens, filename).parse()
