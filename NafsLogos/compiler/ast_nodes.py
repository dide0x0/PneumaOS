from __future__ import annotations

from dataclasses import dataclass, fields, is_dataclass
from typing import Any, Iterator


@dataclass(kw_only=True)
class Node:
    line: int = 0
    col: int = 0


@dataclass
class Expr(Node):
    pass


@dataclass
class Stmt(Node):
    pass


@dataclass
class Program(Node):
    entry: EntryRitual
    source: str = ""
    filename: str = "<nafs>"


@dataclass
class EntryRitual(Node):
    name: str
    ontology: str
    body: list[Stmt]


@dataclass
class FrameShift(Stmt):
    target: str
    kairos: Expr | None = None


@dataclass
class Sharika(Stmt):
    name: str
    body: list[Stmt]


@dataclass
class Mashru(Stmt):
    name: str
    contracts: list[str]
    body: list[Stmt]


@dataclass
class Param(Node):
    name: str
    ontology: str | None
    type_name: str | None


@dataclass
class Muqawala(Stmt):
    name: str
    params: list[Param]
    return_type: str
    body: list[Stmt]


@dataclass
class DaftarDecl(Stmt):
    name: str
    ontology: str
    body: list[Stmt]


@dataclass
class StateBind(Stmt):
    name: str
    ontology: str | None
    type_name: str | None
    value: Expr | None
    mutable: bool = True
    persistent: bool = False


@dataclass
class LedgerOp(Stmt):
    direction: str
    ledger: str
    field_name: str
    amount: Expr | None
    ontology: str | None = None
    pointer: str | None = None


@dataclass
class ControlFlow(Stmt):
    kind: str
    condition: Expr | None
    body: list[Stmt]
    orelse: list[Stmt] | None = None


@dataclass
class ThymosLoop(Stmt):
    kind: str
    condition: Expr
    limit: Expr
    body: list[Stmt]


@dataclass
class KhatarBlock(Stmt):
    fault_kind: str | None
    body: list[Stmt]


@dataclass
class TelosArbah(Stmt):
    value: Expr


@dataclass
class AletheiaAssert(Stmt):
    condition: Expr


@dataclass
class NomosLaw(Stmt):
    condition: Expr
    message: str = ""


@dataclass
class TheoriaTrace(Stmt):
    values: list[Expr]


@dataclass
class DialogosRead(Stmt):
    target: str


@dataclass
class Katharsis(Stmt):
    ledger: str


@dataclass
class SyllogismosBranch(Node):
    condition: Expr
    body: list[Stmt]


@dataclass
class Syllogismos(Stmt):
    branches: list[SyllogismosBranch]
    orelse: list[Stmt] | None = None


@dataclass
class BinaryExpr(Expr):
    op: str
    left: Expr
    right: Expr


@dataclass
class UnaryExpr(Expr):
    op: str
    operand: Expr


@dataclass
class IntLit(Expr):
    value: int


@dataclass
class StringLit(Expr):
    value: str


@dataclass
class BoolLit(Expr):
    value: bool


@dataclass
class Name(Expr):
    value: str


@dataclass
class FieldAccess(Expr):
    base: Expr
    field_name: str


@dataclass
class Argument(Node):
    name: str | None
    value: Expr


@dataclass
class Call(Expr):
    callee: str
    args: list[Argument]


@dataclass
class Assignment(Stmt):
    target: str
    op: str
    value: Expr


@dataclass
class RaasmalDecl(Stmt):
    amount: Expr


@dataclass
class Say(Stmt):
    values: list[Expr]


@dataclass
class FaultRaise(Stmt):
    kind: str
    message: str = ""


@dataclass
class ExprStmt(Stmt):
    value: Expr


@dataclass
class TijaraBlock(Stmt):
    amount: Expr | None
    body: list[Stmt]


def walk(node: Any) -> Iterator[Node]:
    if isinstance(node, Node):
        yield node
        for f in fields(node):
            yield from walk(getattr(node, f.name))
    elif isinstance(node, (list, tuple)):
        for item in node:
            yield from walk(item)
    elif is_dataclass(node):
        for f in fields(node):
            yield from walk(getattr(node, f.name))


def children(node: Node) -> list[Node]:
    result: list[Node] = []
    for f in fields(node):
        value = getattr(node, f.name)
        if isinstance(value, Node):
            result.append(value)
        elif isinstance(value, list):
            result.extend(v for v in value if isinstance(v, Node))
    return result
