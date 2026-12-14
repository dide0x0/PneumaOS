from __future__ import annotations

import re

from .sema import Analysis


class AsmCodegenError(Exception):
    pass


def _label(text: str) -> str:
    value = re.sub(r"[^A-Za-z0-9_]", "_", text)
    if not value or value[0].isdigit():
        value = "_" + value
    return value


def generate_asm(analysis: Analysis) -> str:
    entry = analysis.program.entry
    lines: list[str] = [
        "BITS 64",
        "DEFAULT REL",
        "GLOBAL _start",
        "GLOBAL nafs_entry",
        "SECTION .text",
        "",
        "_start:",
        "    xor rbp, rbp",
        "    and rsp, -16",
        "    call nafs_entry",
        "    cli",
        f".{_label(entry.name)}_halt:",
        "    hlt",
        f"    jmp .{_label(entry.name)}_halt",
        "",
        "nafs_entry:",
        "    push rbp",
        "    mov rbp, rsp",
        "    mov qword [rel nafs_frame], 1",
        "    mov qword [rel nafs_budget_ready], 0",
        "    mov qword [rel nafs_budget], 0",
        "    mov qword [rel nafs_spent], 0",
        "    mov qword [rel nafs_fault_code], 0",
        f"    mov rdi, 1",
        "    call nafs_frame_switch",
    ]
    budget = analysis.budgets.get(entry.name) or analysis.budgets.get("entry")
    if budget is not None:
        lines.extend(
            [
                f"    mov rdi, {int(budget)}",
                "    call nafs_budget_set",
            ]
        )
    for name, value in sorted(analysis.budgets.items()):
        if value is None or name == "entry" or name in analysis.functions:
            continue
        lines.extend(
            [
                f"    mov rdi, {int(value)}",
                "    call nafs_budget_set",
            ]
        )
    for name, ledger in sorted(analysis.ledgers.items()):
        label = _label(name)
        lines.extend(
            [
                f"    mov qword [rel nafs_ledger_{label}_debit], {int(ledger.debit or 0)}",
                f"    mov qword [rel nafs_ledger_{label}_credit], {int(ledger.credit or 0)}",
                f"    mov qword [rel nafs_ledger_{label}_live], {int(ledger.live or 0)}",
                f"    lea rdi, [rel nafs_ledger_{label}_debit]",
                "    call nafs_ledger_seal",
                "    test rax, rax",
                f"    jz .{_label(entry.name)}_fault",
            ]
        )
    for name in sorted(analysis.functions):
        lines.extend(
            [
                f"    mov rdi, {analysis.functions[name].budget or 0}",
                "    call nafs_budget_set",
                "    call nafs_budget_check",
                "    test rax, rax",
                f"    jz .{_label(entry.name)}_fault",
            ]
        )
    lines.extend(
        [
            "    xor eax, eax",
            "    leave",
            "    ret",
            f".{_label(entry.name)}_fault:",
            "    mov rdi, [rel nafs_fault_code]",
            "    call nafs_fault",
            "    mov eax, 1",
            "    leave",
            "    ret",
            "",
            "nafs_frame_switch:",
            "    mov [rel nafs_frame], rdi",
            "    ret",
            "",
            "nafs_budget_set:",
            "    mov [rel nafs_budget_cap], rdi",
            "    mov qword [rel nafs_spent], 0",
            "    mov qword [rel nafs_budget_ready], 1",
            "    xor eax, eax",
            "    ret",
            "",
            "nafs_budget_check:",
            "    cmp qword [rel nafs_budget_ready], 0",
            "    je .budget_ok",
            "    mov rax, [rel nafs_spent]",
            "    add rax, rdi",
            "    cmp rax, [rel nafs_budget_cap]",
            "    jbe .budget_ok",
            "    mov qword [rel nafs_fault_code], 3",
            "    xor eax, eax",
            "    ret",
            ".budget_ok:",
            "    mov eax, 1",
            "    ret",
            "",
            "nafs_ledger_debit:",
            "    push rdi",
            "    mov rdi, rsi",
            "    call nafs_budget_check",
            "    pop rdi",
            "    test rax, rax",
            "    jz .debit_fail",
            "    add [rdi], rsi",
            "    add [rdi + 16], rsi",
            "    add [rel nafs_spent], rsi",
            "    mov eax, 1",
            "    ret",
            ".debit_fail:",
            "    xor eax, eax",
            "    ret",
            "",
            "nafs_ledger_credit:",
            "    cmp rdx, 0",
            "    je .credit_amount",
            "    mov rax, [rdi]",
            "    sub rax, [rdi + 8]",
            "    add [rdi + 8], rax",
            "    mov qword [rdi + 16], 0",
            "    mov eax, 1",
            "    ret",
            ".credit_amount:",
            "    add [rdi + 8], rsi",
            "    cmp qword [rdi + 16], rsi",
            "    jbe .credit_zero_live",
            "    sub [rdi + 16], rsi",
            "    jmp .credit_done",
            ".credit_zero_live:",
            "    mov qword [rdi + 16], 0",
            ".credit_done:",
            "    mov eax, 1",
            "    ret",
            "",
            "nafs_ledger_seal:",
            "    mov rax, [rdi]",
            "    cmp rax, [rdi + 8]",
            "    jne .seal_fail",
            "    cmp qword [rdi + 16], 0",
            "    jne .seal_fail",
            "    mov eax, 1",
            "    ret",
            ".seal_fail:",
            "    mov qword [rel nafs_fault_code], 3",
            "    xor eax, eax",
            "    ret",
            "",
            "nafs_fault:",
            "    mov [rel nafs_fault_code], rdi",
            ".fault_halt:",
            "    hlt",
            "    jmp .fault_halt",
            "",
            "nafs_aletheia:",
            "    test rdi, rdi",
            "    jnz .aletheia_ok",
            "    mov qword [rel nafs_fault_code], 1",
            "    xor eax, eax",
            "    ret",
            ".aletheia_ok:",
            "    mov eax, 1",
            "    ret",
            "",
            "nafs_kairos_tick:",
            "    inc qword [rdi]",
            "    mov rax, [rdi]",
            "    cmp rax, [rdi + 8]",
            "    jbe .tick_ok",
            "    mov qword [rel nafs_fault_code], 3",
            "    xor eax, eax",
            "    ret",
            ".tick_ok:",
            "    mov eax, 1",
            "    ret",
            "",
            "nafs_operator_add:",
            "    mov rax, [rel nafs_frame]",
            "    cmp rax, 0",
            "    jne .add_signed",
            "    add rdi, rsi",
            "    mov rax, rdi",
            "    ret",
            ".add_signed:",
            "    lea rax, [rdi + rsi]",
            "    ret",
            "",
            "nafs_operator_div:",
            "    test rsi, rsi",
            "    jz .div_fault",
            "    mov rax, rdi",
            "    xor rdx, rdx",
            "    div rsi",
            "    ret",
            ".div_fault:",
            "    mov qword [rel nafs_fault_code], 1",
            "    xor eax, eax",
            "    ret",
            "",
            "SECTION .rodata",
            f"nafs_ritual_name: db {_db(entry.name)}",
            f"nafs_ritual_ontology: db {_db(entry.ontology)}",
            f"nafs_source_name: db {_db(analysis.program.filename)}",
            "",
            "SECTION .bss",
            "ALIGN 8",
            "nafs_frame: resq 1",
            "nafs_budget: resq 1",
            "nafs_budget_cap: resq 1",
            "nafs_spent: resq 1",
            "nafs_budget_ready: resq 1",
            "nafs_fault_code: resq 1",
            "nafs_result: resq 1",
        ]
    )
    for name in sorted(analysis.ledgers):
        label = _label(name)
        lines.extend(
            [
                f"nafs_ledger_{label}_debit: resq 1",
                f"nafs_ledger_{label}_credit: resq 1",
                f"nafs_ledger_{label}_live: resq 1",
            ]
        )
    lines.extend([""])
    return "\n".join(lines)


def validate_asm(source: str) -> list[str]:
    issues: list[str] = []
    if "BITS 64" not in source:
        issues.append("missing BITS 64 directive")
    if "SECTION .text" not in source:
        issues.append("missing text section")
    if "GLOBAL _start" not in source:
        issues.append("missing _start export")
    for label in ("nafs_entry", "nafs_ledger_debit", "nafs_ledger_credit", "nafs_budget_check", "nafs_kairos_tick", "nafs_aletheia", "nafs_fault"):
        if label not in source:
            issues.append(f"missing assembly symbol {label}")
    defined = set(re.findall(r"^\s*([A-Za-z_.][A-Za-z0-9_.$]*):", source, re.MULTILINE))
    labels = re.findall(r"^\s*([A-Za-z_.][A-Za-z0-9_.$]*):", source, re.MULTILINE)
    for label in sorted(set(labels)):
        if labels.count(label) > 1:
            issues.append(f"duplicate assembly label {label}")
    referenced = set(
        re.findall(r"^\s*(?:call|jmp|j[a-z]+)\s+([A-Za-z_.][A-Za-z0-9_.$]*)", source, re.MULTILINE)
    )
    for label in sorted(referenced - defined):
        issues.append(f"undefined assembly label {label}")
    for marker in ("TODO", "FIXME", "stub"):
        if marker in source:
            issues.append(f"forbidden placeholder {marker}")
    return issues


def _db(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'
