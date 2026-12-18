from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from typing import Sequence

ROOT = pathlib.Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))

from compiler.bytecode import BytecodeProgram, compile_bytecode
from compiler.codegen_asm import generate_asm, validate_asm
from compiler.codegen_c import generate_c, validate_c
from compiler.hypergraph import build_graph
from compiler.lexer import LexError, tokenize
from compiler.parser import ParseError, parse
from compiler.sema import Analysis, SemanticError, analyze
from compiler.vm import ExecutionResult, VM, run_bytecode

EXAMPLE_NAMES = (
    "hello_ritual.nafs",
    "frame_duality.nafs",
    "greek_ontology.nafs",
    "muqawala_mashru.nafs",
    "iflas_khatar.nafs",
    "sharika_ledger.nafs",
    "prosopon_law.nafs",
)
SPEC_HEADINGS = (
    "## Rationale",
    "## Lexical Structure",
    "## Grammar",
    "## Operator Matrix",
    "## Ledger Invariants",
    "## Fault Taxonomy",
    "## Examples",
)


class CliError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code} {message}")
        self.code = code
        self.message = message


def _read(path: str) -> str:
    try:
        return pathlib.Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise CliError("E_CLI_IO", f"{path}: {exc}") from exc


def _compile(source: str, filename: str) -> tuple[Analysis, BytecodeProgram]:
    tree = parse(source, filename)
    analysis = analyze(tree)
    return analysis, compile_bytecode(analysis)


def _fmt_budgets(analysis: Analysis) -> str:
    return ",".join(f"{name}={value}" for name, value in sorted(analysis.budgets.items()))


def _fmt_ledgers(analysis: Analysis) -> str:
    parts: list[str] = []
    for name, ledger in sorted(analysis.ledgers.items()):
        if ledger.debit is None or ledger.credit is None:
            parts.append(f"{name}=dynamic")
        else:
            parts.append(f"{name}={ledger.debit}/{ledger.credit}/{ledger.live}")
    return ",".join(parts) or "none"


def _run_result(result: ExecutionResult) -> int:
    if result.output:
        sys.stdout.write(result.stdout + "\n")
    return 0 if result.ok else 1


def _handle_error(exc: Exception) -> int:
    if isinstance(exc, (LexError, ParseError, SemanticError)):
        print(f"{exc.code} {exc.line}:{exc.col} {exc.message}")
        return 2
    if isinstance(exc, CliError):
        print(f"{exc.code} {exc.message}")
        return 2
    raise exc


def cmd_lex(args: argparse.Namespace) -> int:
    tokens = tokenize(_read(args.file), args.file)
    for token in tokens:
        record = {
            "kind": token.kind,
            "value": token.value,
            "line": token.line,
            "col": token.col,
            "depth": token.depth,
            "bracket_depth": token.bracket_depth,
            "frame_hint": token.frame_hint,
        }
        print(json.dumps(record, sort_keys=True))
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    analysis, program = _compile(_read(args.file), args.file)
    graph = build_graph(analysis)
    print(f"ok {args.file}")
    print(f"frames {','.join(analysis.frames)}")
    print(f"functions {len(analysis.functions)}")
    print(f"contracts {len(analysis.contracts)}")
    print(f"ledgers {_fmt_ledgers(analysis)}")
    print(f"budgets {_fmt_budgets(analysis)}")
    print(f"opcodes {','.join(program.opcodes)}")
    print(f"cycles {len(graph.cycles)}")
    print(f"unreachable {len(graph.unreachable)}")
    print(f"leaks {len(graph.leaks)}")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    analysis, program = _compile(_read(args.file), args.file)
    if args.stdin:
        machine = VM(program, analysis)
        machine.inputs = _read(args.stdin).splitlines()
        return _run_result(machine.run())
    return _run_result(run_bytecode(program, analysis))


def cmd_graph(args: argparse.Namespace) -> int:
    analysis, _ = _compile(_read(args.file), args.file)
    print(build_graph(analysis).dump())
    return 0


def cmd_disasm(args: argparse.Namespace) -> int:
    _, program = _compile(_read(args.file), args.file)
    print(program.disassemble())
    return 0


def _write_output(text: str, output: str | None, kind: str) -> int:
    if output is None:
        sys.stdout.write(text)
        if not text.endswith("\n"):
            sys.stdout.write("\n")
        return 0
    path = pathlib.Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    print(f"{kind} {path}")
    return 0


def cmd_emit_c(args: argparse.Namespace) -> int:
    analysis, _ = _compile(_read(args.file), args.file)
    text = generate_c(analysis)
    issues = validate_c(text)
    if issues:
        raise CliError("E_CODEGEN_C", "; ".join(issues))
    return _write_output(text, args.out or args.output, "c")


def cmd_emit_asm(args: argparse.Namespace) -> int:
    analysis, _ = _compile(_read(args.file), args.file)
    text = generate_asm(analysis)
    issues = validate_asm(text)
    if issues:
        raise CliError("E_CODEGEN_ASM", "; ".join(issues))
    return _write_output(text, args.out or args.output, "asm")


def _spec_examples(spec: str) -> dict[str, str]:
    spec = spec.replace("\r\n", "\n")
    examples: dict[str, str] = {}
    pattern = re.compile(
        r"^### Example: ([^\n]+)\n(.*?)(?=^### Example: |\Z)",
        re.MULTILINE | re.DOTALL,
    )
    output_pattern = re.compile(r"Expected VM output:\s*\n```text\n(.*?)\n```", re.DOTALL)
    for match in pattern.finditer(spec):
        name = match.group(1).strip()
        output_match = output_pattern.search(match.group(2))
        if output_match is None:
            raise CliError("E_SPEC_OUTPUT", f"missing expected output for {name}")
        examples[name] = output_match.group(1) + "\n"
    return examples


def cmd_spec_check(args: argparse.Namespace) -> int:
    spec = _read(args.spec)
    for heading in SPEC_HEADINGS:
        if heading not in spec:
            raise CliError("E_SPEC_SECTION", f"missing {heading}")
    provided = _spec_examples(spec)
    expected_names = set(EXAMPLE_NAMES)
    if set(provided) != expected_names:
        missing = sorted(expected_names - set(provided))
        extra = sorted(set(provided) - expected_names)
        raise CliError("E_SPEC_EXAMPLES", f"missing={missing} extra={extra}")
    examples_dir = pathlib.Path(args.examples)
    for name in EXAMPLE_NAMES:
        path = examples_dir / name
        source = _read(str(path))
        _, program = _compile(source, str(path))
        result = run_bytecode(program)
        actual = result.stdout + ("\n" if result.output else "")
        if actual != provided[name]:
            raise CliError("E_SPEC_OUTPUT", f"output mismatch for {name}")
        if result.status != "ok":
            raise CliError("E_SPEC_STATUS", f"{name} ended with {result.status}")
    print("spec ok")
    print(f"examples {len(EXAMPLE_NAMES)}")
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="nafs", description="NafsLogos toolchain")
    sub = parser.add_subparsers(dest="command", required=True)

    lex = sub.add_parser("lex", help="dump normalized tokens")
    lex.add_argument("file")
    lex.set_defaults(func=cmd_lex)

    check = sub.add_parser("check", help="parse, analyze, and summarize")
    check.add_argument("file")
    check.set_defaults(func=cmd_check)

    run = sub.add_parser("run", help="execute bytecode on the VM")
    run.add_argument("file")
    run.add_argument("--stdin", help="file whose lines feed dialogos")
    run.set_defaults(func=cmd_run)

    graph = sub.add_parser("graph", help="dump the semantic hypergraph")
    graph.add_argument("file")
    graph.set_defaults(func=cmd_graph)

    disasm = sub.add_parser("disasm", help="dump bytecode instructions")
    disasm.add_argument("file")
    disasm.set_defaults(func=cmd_disasm)

    emit_c = sub.add_parser("build-c", aliases=["emit-c"], help="generate freestanding C99")
    emit_c.add_argument("file")
    emit_c.add_argument("out", nargs="?")
    emit_c.add_argument("-o", "--output")
    emit_c.set_defaults(func=cmd_emit_c)

    emit_asm = sub.add_parser("build-asm", aliases=["emit-asm"], help="generate x86_64 NASM")
    emit_asm.add_argument("file")
    emit_asm.add_argument("out", nargs="?")
    emit_asm.add_argument("-o", "--output")
    emit_asm.set_defaults(func=cmd_emit_asm)

    spec = sub.add_parser("spec-check", help="verify SPEC.md against the examples")
    spec.add_argument("spec", nargs="?", default=str(ROOT / "SPEC.md"))
    spec.add_argument("--examples", default=str(ROOT / "examples"))
    spec.set_defaults(func=cmd_spec_check)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    try:
        return int(args.func(args))
    except (LexError, ParseError, SemanticError, CliError) as exc:
        return _handle_error(exc)


if __name__ == "__main__":
    raise SystemExit(main())
