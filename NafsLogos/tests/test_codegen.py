import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from compiler.codegen_asm import generate_asm, validate_asm  # noqa: E402
from compiler.codegen_c import generate_c, validate_c  # noqa: E402
from compiler.parser import parse  # noqa: E402
from compiler.sema import analyze  # noqa: E402

EXAMPLES = ROOT / "examples"


def analysis_for(name: str):
    path = EXAMPLES / name
    return analyze(parse(path.read_text(encoding="utf-8"), name))


class CodegenTest(unittest.TestCase):
    EXAMPLES_C = (
        "hello_ritual.nafs",
        "frame_duality.nafs",
        "greek_ontology.nafs",
        "muqawala_mashru.nafs",
        "iflas_khatar.nafs",
        "sharika_ledger.nafs",
        "prosopon_law.nafs",
    )

    def test_c_generation_is_freestanding_and_valid(self):
        for name in self.EXAMPLES_C:
            with self.subTest(example=name):
                source = generate_c(analysis_for(name))
                self.assertEqual(validate_c(source), [])
                self.assertNotIn("#include", source)
                self.assertNotIn("printf", source)
                self.assertNotIn("malloc", source)
                self.assertNotIn("main(", source)
                for typedef in ("nafs_u8", "nafs_i8", "nafs_u16", "nafs_i16", "nafs_u32", "nafs_i32", "nafs_u64", "nafs_i64"):
                    self.assertIn(f"typedef", source)
                    self.assertIn(typedef, source)
                self.assertIn("int nafs_entry(NafsSink sink)", source)
                self.assertIn("static int nafs_run(NafsSink sink)", source)

    def test_c_has_no_multiline_string_literals(self):
        for name in self.EXAMPLES_C:
            with self.subTest(example=name):
                source = generate_c(analysis_for(name))
                for number, line in enumerate(source.splitlines(), 1):
                    if line.count('"') % 2 == 1:
                        self.fail(f"{name}: unterminated string literal at line {number}: {line!r}")

    def test_c_contains_ledger_and_budget_runtime(self):
        source = generate_c(analysis_for("iflas_khatar.nafs"))
        for symbol in ("nafs_ledger_debit", "nafs_ledger_credit", "nafs_ledger_seal", "nafs_budget_check", "nafs_fault_set"):
            self.assertIn(symbol, source)
        self.assertIn("nafs_l_1_hisab", source)
        self.assertIn("nafs_budget_set(&nafs_runtime, (nafs_u64)(10))", source)
        self.assertIn("nafs_budget_set(&nafs_runtime, (nafs_u64)(32))", source)

    def test_c_is_deterministic(self):
        analysis = analysis_for("frame_duality.nafs")
        self.assertEqual(generate_c(analysis), generate_c(analysis))
        source = generate_c(analysis)
        self.assertIn("NAFS_FRAME_ID", source)
        self.assertIn("NAFS_FRAME_EGO", source)
        self.assertIn("NAFS_FRAME_SUPEREGO", source)

    def test_asm_generation_is_structurally_valid(self):
        for name in ("hello_ritual.nafs", "sharika_ledger.nafs", "canonical.nafs"):
            with self.subTest(example=name):
                if name == "canonical.nafs":
                    path = ROOT / "tests" / name
                    analysis = analyze(parse(path.read_text(encoding="utf-8"), name))
                else:
                    analysis = analysis_for(name)
                source = generate_asm(analysis)
                self.assertEqual(validate_asm(source), [])
                self.assertIn("BITS 64", source)
                self.assertIn("GLOBAL _start", source)
                self.assertIn("GLOBAL nafs_entry", source)
                self.assertIn("SECTION .text", source)
                self.assertIn("SECTION .rodata", source)
                self.assertIn("SECTION .bss", source)
                self.assertNotIn("#include", source)

    def test_asm_embeds_static_ledger_and_budget_facts(self):
        analysis = analysis_for("sharika_ledger.nafs")
        source = generate_asm(analysis)
        self.assertIn("nafs_ledger_kitab_debit", source)
        self.assertIn("nafs_ledger_safqa_debit", source)
        self.assertIn("mov qword [rel nafs_ledger_kitab_debit], 30", source)
        self.assertIn("mov qword [rel nafs_ledger_safqa_credit], 12", source)
        canonical = analyze(parse((ROOT / "tests" / "canonical.nafs").read_text(encoding="utf-8"), "canonical.nafs"))
        canonical_source = generate_asm(canonical)
        self.assertIn("mov rdi, 256", canonical_source)
        self.assertIn("mov rdi, 64", canonical_source)

    def test_asm_is_deterministic(self):
        analysis = analysis_for("greek_ontology.nafs")
        first = generate_asm(analysis)
        second = generate_asm(analysis)
        self.assertEqual(first, second)
        labels = re.findall(r"^([A-Za-z_.][A-Za-z0-9_.$]*):", first, re.MULTILINE)
        self.assertEqual(len(labels), len(set(labels)))

    def test_validation_rejects_broken_output(self):
        self.assertTrue(validate_c("#include <stdio.h>\nint main(void) { return 0; }\n"))
        self.assertTrue(validate_asm("SECTION .text\n_start:\n    call missing_label\n"))


if __name__ == "__main__":
    unittest.main()
