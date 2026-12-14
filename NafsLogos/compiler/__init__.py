from __future__ import annotations

from .bytecode import BytecodeProgram, CodeObject, Instruction, compile_bytecode
from .cli import main
from .codegen_asm import generate_asm, validate_asm
from .codegen_c import generate_c, validate_c
from .hypergraph import Hypergraph, build_graph
from .lexer import LexError, Token, tokenize
from .parser import ParseError, parse
from .sema import Analysis, SemanticError, analyze
from .vm import ExecutionResult, VM, run_bytecode, run_source

__all__ = [
    "Analysis",
    "BytecodeProgram",
    "CodeObject",
    "ExecutionResult",
    "Hypergraph",
    "Instruction",
    "LexError",
    "ParseError",
    "SemanticError",
    "Token",
    "VM",
    "analyze",
    "build_graph",
    "compile_bytecode",
    "generate_asm",
    "generate_c",
    "main",
    "parse",
    "run_bytecode",
    "run_source",
    "tokenize",
    "validate_asm",
    "validate_c",
]
