from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from . import ast_nodes as ast
from .sema import Analysis


@dataclass(frozen=True, order=True)
class GraphNode:
    id: str
    kind: str
    label: str


@dataclass(frozen=True, order=True)
class GraphEdge:
    source: str
    target: str
    kind: str


@dataclass
class Hypergraph:
    nodes: dict[str, GraphNode] = field(default_factory=dict)
    edges: set[GraphEdge] = field(default_factory=set)
    obligations: dict[str, tuple[str, ...]] = field(default_factory=dict)
    cycles: tuple[tuple[str, ...], ...] = ()
    unreachable: tuple[str, ...] = ()
    leaks: tuple[str, ...] = ()

    def add_node(self, node_id: str, kind: str, label: str) -> str:
        self.nodes[node_id] = GraphNode(node_id, kind, label)
        return node_id

    def add_edge(self, source: str, target: str, kind: str) -> None:
        if source in self.nodes and target in self.nodes and source != target:
            self.edges.add(GraphEdge(source, target, kind))

    def sorted_nodes(self) -> tuple[GraphNode, ...]:
        return tuple(self.nodes[key] for key in sorted(self.nodes))

    def sorted_edges(self) -> tuple[GraphEdge, ...]:
        return tuple(sorted(self.edges))

    def dependencies(self, node_id: str) -> tuple[str, ...]:
        return tuple(sorted(edge.target for edge in self.edges if edge.source == node_id))

    def dump(self) -> str:
        lines: list[str] = []
        for node in self.sorted_nodes():
            lines.append(f"node {node.id} kind={node.kind} label={node.label}")
        for edge in self.sorted_edges():
            lines.append(f"edge {edge.source} -> {edge.target} kind={edge.kind}")
        for cycle in self.cycles:
            lines.append("cycle " + " -> ".join(cycle))
        if not self.cycles:
            lines.append("cycle none")
        for node_id in self.unreachable:
            lines.append(f"unreachable {node_id}")
        if not self.unreachable:
            lines.append("unreachable none")
        for node_id in self.leaks:
            lines.append(f"leak {node_id}")
        if not self.leaks:
            lines.append("leak none")
        for node_id in sorted(self.obligations):
            for obligation in self.obligations[node_id]:
                lines.append(f"obligation {node_id} {obligation}")
        return "\n".join(lines)


class Builder:
    def __init__(self, analysis: Analysis):
        self.analysis = analysis
        self.graph = Hypergraph()
        self.scopes: list[dict[str, str]] = []
        self.owner = "ritual"
        self.functions_touched: set[str] = set()

    def resolve(self, name: str) -> str | None:
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        return None

    def expr_deps(self, expr: ast.Expr, owner: str) -> None:
        if isinstance(expr, ast.Name):
            dep = self.resolve(expr.value)
            if dep is not None:
                self.graph.add_edge(owner, dep, "dependency")
            elif expr.value in self.analysis.functions:
                self.graph.add_edge(owner, f"mashru:{expr.value}", "dependency")
        elif isinstance(expr, ast.FieldAccess):
            self.expr_deps(expr.base, owner)
        elif isinstance(expr, ast.Call):
            for arg in expr.args:
                self.expr_deps(arg.value, owner)
            callee = expr.callee
            if callee in self.analysis.functions:
                node_id = f"call:{callee}:{expr.line}:{expr.col}"
                self.graph.add_node(node_id, "call", callee)
                self.graph.add_edge(owner, node_id, "dependency")
                self.graph.add_edge(node_id, f"mashru:{callee}", "call")
                self.graph.add_edge(owner, f"mashru:{callee}", "exec")
                if callee not in self.functions_touched:
                    self.functions_touched.add(callee)
                    self.build_function(callee)
        elif isinstance(expr, ast.BinaryExpr):
            self.expr_deps(expr.left, owner)
            self.expr_deps(expr.right, owner)
        elif isinstance(expr, ast.UnaryExpr):
            self.expr_deps(expr.operand, owner)

    def build(self) -> Hypergraph:
        entry = self.analysis.program.entry
        self.graph.add_node("ritual", "ritual", entry.name)
        self.owner = "ritual"
        self.scopes.append({})
        for stmt in entry.body:
            self.build_statement(stmt, "ritual")
        self.scopes.pop()
        self.compute_obligations()
        self.graph.cycles = self.find_cycles()
        self.graph.unreachable = self.find_unreachable()
        self.graph.leaks = self.find_leaks()
        return self.graph

    def build_statement(self, stmt: ast.Stmt, owner: str) -> None:
        if isinstance(stmt, ast.Sharika):
            node_id = f"sharika:{stmt.name}"
            self.graph.add_node(node_id, "sharika", stmt.name)
            self.graph.add_edge(owner, node_id, "exec")
            self.graph.add_edge(owner, node_id, "contains")
            self.scopes.append({})
            for child in stmt.body:
                self.build_statement(child, node_id)
            self.scopes.pop()
        elif isinstance(stmt, ast.DaftarDecl):
            node_id = f"ledger:{stmt.name}"
            self.graph.add_node(node_id, "ledger", stmt.name)
            self.graph.add_edge(owner, node_id, "exec")
            self.graph.add_edge(owner, node_id, "contains")
            self.scopes[-1][stmt.name] = node_id
            for child in stmt.body:
                self.build_statement(child, node_id)
        elif isinstance(stmt, ast.StateBind):
            node_id = f"state:{stmt.name}"
            if node_id in self.graph.nodes:
                suffix = 2
                while f"{node_id}:{suffix}" in self.graph.nodes:
                    suffix += 1
                node_id = f"{node_id}:{suffix}"
            self.graph.add_node(node_id, "state", stmt.name)
            self.graph.add_edge(owner, node_id, "exec")
            self.graph.add_edge(owner, node_id, "contains")
            if stmt.value is not None:
                self.expr_deps(stmt.value, node_id)
            self.scopes[-1][stmt.name] = node_id
        elif isinstance(stmt, ast.LedgerOp):
            ledger = self.resolve(stmt.ledger)
            if ledger is not None:
                if stmt.amount is not None:
                    self.expr_deps(stmt.amount, owner)
                self.graph.add_edge(owner, ledger, "dependency")
                self.graph.add_edge(owner, ledger, "obligation")
                self.graph.add_node(f"op:{stmt.direction}:{stmt.line}:{stmt.col}", "operation", stmt.direction)
                op_id = f"op:{stmt.direction}:{stmt.line}:{stmt.col}"
                self.graph.add_edge(owner, op_id, "exec")
                self.graph.add_edge(owner, op_id, "contains")
                self.graph.add_edge(op_id, ledger, "dependency")
        elif isinstance(stmt, ast.RaasmalDecl):
            self.expr_deps(stmt.amount, owner)
            self.graph.add_node(f"budget:{stmt.line}:{stmt.col}", "budget", "raasmal")
            self.graph.add_edge(owner, f"budget:{stmt.line}:{stmt.col}", "contains")
        elif isinstance(stmt, ast.Muqawala):
            node_id = f"contract:{stmt.name}"
            self.graph.add_node(node_id, "contract", stmt.name)
            self.graph.add_edge(owner, node_id, "declare")
            self.graph.add_edge(owner, node_id, "contains")
            self.scopes.append({})
            for param in stmt.params:
                param_id = f"param:{stmt.name}:{param.name}"
                self.graph.add_node(param_id, "param", param.name)
                self.graph.add_edge(node_id, param_id, "signature")
                self.scopes[-1][param.name] = param_id
            for child in stmt.body:
                self.build_statement(child, node_id)
            self.scopes.pop()
        elif isinstance(stmt, ast.Mashru):
            node_id = f"mashru:{stmt.name}"
            if node_id not in self.graph.nodes:
                self.graph.add_node(node_id, "mashru", stmt.name)
            self.graph.add_edge(owner, node_id, "declare")
            self.graph.add_edge(owner, node_id, "contains")
            self.build_function(stmt.name)
        elif isinstance(stmt, ast.ControlFlow):
            if stmt.condition is not None:
                self.expr_deps(stmt.condition, owner)
            for child in stmt.body:
                self.build_statement(child, owner)
            for child in stmt.orelse or []:
                self.build_statement(child, owner)
        elif isinstance(stmt, ast.ThymosLoop):
            self.expr_deps(stmt.condition, owner)
            self.expr_deps(stmt.limit, owner)
            for child in stmt.body:
                self.build_statement(child, owner)
        elif isinstance(stmt, ast.KhatarBlock):
            for child in stmt.body:
                self.build_statement(child, owner)
        elif isinstance(stmt, ast.TelosArbah):
            self.expr_deps(stmt.value, owner)
            self.graph.add_node(f"telos:{stmt.line}:{stmt.col}", "telos", "arbah")
            self.graph.add_edge(owner, f"telos:{stmt.line}:{stmt.col}", "exec")
        elif isinstance(stmt, ast.AletheiaAssert):
            self.expr_deps(stmt.condition, owner)
            self.graph.add_node(f"aletheia:{stmt.line}:{stmt.col}", "aletheia", "assert")
            self.graph.add_edge(owner, f"aletheia:{stmt.line}:{stmt.col}", "exec")
        elif isinstance(stmt, ast.Assignment):
            self.expr_deps(stmt.value, owner)
        elif isinstance(stmt, ast.Say):
            for value in stmt.values:
                self.expr_deps(value, owner)
        elif isinstance(stmt, ast.ExprStmt):
            self.expr_deps(stmt.value, owner)
        elif isinstance(stmt, ast.TijaraBlock):
            if stmt.amount is not None:
                self.expr_deps(stmt.amount, owner)
            self.scopes.append({})
            for child in stmt.body:
                self.build_statement(child, owner)
            self.scopes.pop()
        elif isinstance(stmt, ast.FrameShift):
            if stmt.kairos is not None:
                self.expr_deps(stmt.kairos, owner)
        elif isinstance(stmt, ast.FaultRaise):
            node_id = f"fault:{stmt.kind}:{stmt.line}:{stmt.col}"
            self.graph.add_node(node_id, "fault", stmt.kind)
            self.graph.add_edge(owner, node_id, "exec")
        elif isinstance(stmt, ast.NomosLaw):
            node_id = f"nomos:{stmt.line}:{stmt.col}"
            self.graph.add_node(node_id, "nomos", stmt.message or "law")
            self.graph.add_edge(owner, node_id, "exec")
            self.expr_deps(stmt.condition, node_id)
            fault_id = f"fault:aporia:{stmt.line}:{stmt.col}"
            self.graph.add_node(fault_id, "fault", "aporia")
            self.graph.add_edge(node_id, fault_id, "dependency")
            self.graph.add_edge(node_id, fault_id, "obligation")
        elif isinstance(stmt, ast.TheoriaTrace):
            node_id = f"theoria:{stmt.line}:{stmt.col}"
            self.graph.add_node(node_id, "theoria", "trace")
            self.graph.add_edge(owner, node_id, "exec")
            for value in stmt.values:
                self.expr_deps(value, node_id)
        elif isinstance(stmt, ast.DialogosRead):
            node_id = f"dialogos:{stmt.line}:{stmt.col}"
            self.graph.add_node(node_id, "dialogos", stmt.target)
            self.graph.add_edge(owner, node_id, "exec")
            target = self.resolve(stmt.target)
            if target is not None:
                self.graph.add_edge(node_id, target, "dependency")
        elif isinstance(stmt, ast.Katharsis):
            node_id = f"katharsis:{stmt.line}:{stmt.col}"
            self.graph.add_node(node_id, "katharsis", stmt.ledger)
            self.graph.add_edge(owner, node_id, "exec")
            ledger = self.resolve(stmt.ledger)
            if ledger is not None:
                self.graph.add_edge(node_id, ledger, "obligation")
        elif isinstance(stmt, ast.Syllogismos):
            node_id = f"syllogismos:{stmt.line}:{stmt.col}"
            self.graph.add_node(node_id, "syllogismos", "chain")
            self.graph.add_edge(owner, node_id, "exec")
            for branch in stmt.branches:
                self.expr_deps(branch.condition, node_id)
                for child in branch.body:
                    self.build_statement(child, node_id)
            for child in stmt.orelse or []:
                self.build_statement(child, node_id)

    def build_function(self, name: str) -> None:
        function = self.analysis.functions.get(name)
        if function is None:
            return
        node_id = f"mashru:{name}"
        if node_id not in self.graph.nodes:
            self.graph.add_node(node_id, "mashru", name)
        self.functions_touched.add(name)
        self.scopes.append({})
        for contract in function.contracts:
            self.graph.add_edge(node_id, f"contract:{contract}", "dependency")
        for param_name, symbol in function.params.items():
            param_id = f"param:{name}:{param_name}"
            self.graph.add_node(param_id, "param", param_name)
            self.graph.add_edge(node_id, param_id, "signature")
            self.scopes[-1][param_name] = param_id
        for child in function.node.body:
            self.build_statement(child, node_id)
        self.scopes.pop()

    def compute_obligations(self) -> None:
        obligations: dict[str, set[str]] = {node_id: set() for node_id in self.graph.nodes}
        for node_id, node in self.graph.nodes.items():
            if node.kind == "ledger":
                obligations[node_id].add("balanced")
            if node.kind == "contract":
                contract = self.analysis.contracts.get(node.label)
                if contract is not None:
                    for obligation in contract.obligations:
                        obligations[node_id].add(obligation)
                    obligations[node_id].add(f"contract:{node.label}")
            if node.kind == "mashru":
                function = self.analysis.functions.get(node.label)
                if function is not None:
                    for contract_name in function.contracts:
                        contract = self.analysis.contracts.get(contract_name)
                        if contract is not None:
                            obligations[node_id].add(f"contract:{contract_name}")
                            for obligation in contract.obligations:
                                obligations[node_id].add(obligation)
            if node.kind == "fault":
                obligations[node_id].add(f"fault:{node.label}")
        changed = True
        while changed:
            changed = False
            for edge in tuple(self.graph.edges):
                if edge.kind not in {"dependency", "call", "signature", "obligation"}:
                    continue
                merged = obligations[edge.source] | obligations[edge.target]
                if merged != obligations[edge.source]:
                    obligations[edge.source] = merged
                    changed = True
        self.graph.obligations = {
            node_id: tuple(sorted(values))
            for node_id, values in sorted(obligations.items())
            if values
        }

    def find_cycles(self) -> tuple[tuple[str, ...], ...]:
        graph: dict[str, list[str]] = {node_id: [] for node_id in self.graph.nodes}
        for edge in self.graph.edges:
            if edge.kind in {"dependency", "call", "obligation"}:
                graph[edge.source].append(edge.target)
        for key in graph:
            graph[key] = sorted(set(graph[key]))
        state: dict[str, int] = {}
        stack: list[str] = []
        found: set[tuple[str, ...]] = set()

        def visit(node_id: str) -> None:
            state[node_id] = 1
            stack.append(node_id)
            for nxt in graph.get(node_id, ()): 
                if state.get(nxt, 0) == 0:
                    visit(nxt)
                elif state.get(nxt) == 1:
                    start = stack.index(nxt)
                    cycle = tuple(stack[start:] + [nxt])
                    minimum = min(cycle[:-1])
                    rotate = cycle[:-1].index(minimum)
                    canonical = cycle[:-1][rotate:] + cycle[:-1][:rotate] + (minimum,)
                    found.add(canonical)
            stack.pop()
            state[node_id] = 2

        for node_id in sorted(self.graph.nodes):
            if state.get(node_id, 0) == 0:
                visit(node_id)
        return tuple(sorted(found))

    def find_unreachable(self) -> tuple[str, ...]:
        outgoing: dict[str, list[str]] = {node_id: [] for node_id in self.graph.nodes}
        for edge in self.graph.edges:
            if edge.kind in {"exec", "call", "dependency", "signature"}:
                outgoing[edge.source].append(edge.target)
        reached: set[str] = set()
        stack = ["ritual"]
        while stack:
            node_id = stack.pop()
            if node_id in reached:
                continue
            reached.add(node_id)
            stack.extend(outgoing.get(node_id, ()))
        excluded_kinds = {"budget"}
        return tuple(
            sorted(
                node_id
                for node_id, node in self.graph.nodes.items()
                if node_id not in reached and node.kind not in excluded_kinds
            )
        )

    def find_leaks(self) -> tuple[str, ...]:
        leaks: list[str] = []
        for name, ledger in self.analysis.ledgers.items():
            if ledger.balanced is False and not ledger.dynamic:
                leaks.append(f"ledger:{name}")
        return tuple(sorted(leaks))


def build_graph(analysis: Analysis) -> Hypergraph:
    return Builder(analysis).build()


def dependencies(graph: Hypergraph, node_id: str) -> tuple[str, ...]:
    return graph.dependencies(node_id)
