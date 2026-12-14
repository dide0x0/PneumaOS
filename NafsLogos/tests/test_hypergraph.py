import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from compiler.hypergraph import build_graph  # noqa: E402
from compiler.parser import parse  # noqa: E402
from compiler.sema import analyze  # noqa: E402

EXAMPLES = ROOT / "examples"
CANONICAL = pathlib.Path(__file__).with_name("canonical.nafs")


def graph_for(source: str):
    return build_graph(analyze(parse(source, "graph.nafs")))


class HypergraphTest(unittest.TestCase):
    def test_canonical_graph_is_deterministic_and_clean(self):
        source = CANONICAL.read_text(encoding="utf-8")
        first = graph_for(source)
        second = graph_for(source)
        self.assertEqual(first.dump(), second.dump())
        self.assertEqual(first.cycles, ())
        self.assertEqual(first.unreachable, ())
        self.assertEqual(first.leaks, ())
        self.assertIn("node ledger:d kind=ledger label=d", first.dump())
        self.assertIn("edge ritual -> sharika:tijara kind=exec", first.dump())

    def test_canonical_obligation_propagation(self):
        graph = graph_for(CANONICAL.read_text(encoding="utf-8"))
        function_obligations = graph.obligations["mashru:hisab"]
        self.assertIn("balanced", function_obligations)
        self.assertIn("contract:siyasa", function_obligations)
        self.assertIn("invariant", function_obligations)
        call_id = next(node_id for node_id in graph.obligations if node_id.startswith("call:hisab"))
        self.assertIn("contract:siyasa", graph.obligations[call_id])
        sharika_obligations = graph.obligations["sharika:tijara"]
        self.assertIn("balanced", sharika_obligations)

    def test_examples_build_clean_graphs(self):
        for path in sorted(EXAMPLES.glob("*.nafs")):
            with self.subTest(path=path.name):
                graph = graph_for(path.read_text(encoding="utf-8"))
                self.assertEqual(graph.cycles, ())
                self.assertEqual(graph.unreachable, ())
                self.assertEqual(graph.leaks, ())

    def test_cycle_detection(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "mashru f() do\n"
            "    iza_kan batil do\n"
            "        f()\n"
            "    nihaya\n"
            "    telos arbah 0\n"
            "nihaya\n"
            "iza_kan batil do\n"
            "    f()\n"
            "nihaya\n"
            "telos arbah 0\n"
            "nihaya\n"
        )
        graph = graph_for(source)
        self.assertTrue(graph.cycles)
        cycle = graph.cycles[0]
        self.assertEqual(cycle[0], cycle[-1])
        self.assertIn("mashru:f", cycle)
        self.assertIn("call:f:4:9", cycle)

    def test_unreachable_function(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "mashru f() do\n"
            "    telos arbah 0\n"
            "nihaya\n"
            "telos arbah 0\n"
            "nihaya\n"
        )
        graph = graph_for(source)
        self.assertIn("mashru:f", graph.unreachable)

    def test_leak_detection(self):
        source = (
            "marhabam ana a kaiva halok [ousia: mudir]\n"
            "kan daftar d : eidos do\n"
            "    istithmar hyle 4 -> d.debit\n"
            "nihaya\n"
            "telos arbah 0\n"
            "nihaya\n"
        )
        graph = graph_for(source)
        self.assertIn("ledger:d", graph.leaks)
        self.assertIn("leak ledger:d", graph.dump())

    def test_dependency_lookup_and_sorted_edges(self):
        graph = graph_for(CANONICAL.read_text(encoding="utf-8"))
        dependencies = graph.dependencies("sharika:tijara")
        self.assertEqual(dependencies, tuple(sorted(dependencies)))
        self.assertIn("ledger:d", dependencies)
        self.assertEqual(graph.sorted_edges(), tuple(sorted(graph.edges)))
        self.assertEqual([node.id for node in graph.sorted_nodes()], sorted(graph.nodes))


if __name__ == "__main__":
    unittest.main()
