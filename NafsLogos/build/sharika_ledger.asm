BITS 64
DEFAULT REL
GLOBAL _start
GLOBAL nafs_entry
SECTION .text

_start:
    xor rbp, rbp
    and rsp, -16
    call nafs_entry
    cli
.daftari_halt:
    hlt
    jmp .daftari_halt

nafs_entry:
    push rbp
    mov rbp, rsp
    mov qword [rel nafs_frame], 1
    mov qword [rel nafs_budget_ready], 0
    mov qword [rel nafs_budget], 0
    mov qword [rel nafs_spent], 0
    mov qword [rel nafs_fault_code], 0
    mov rdi, 1
    call nafs_frame_switch
    mov rdi, 40
    call nafs_budget_set
    mov qword [rel nafs_ledger_kitab_debit], 30
    mov qword [rel nafs_ledger_kitab_credit], 30
    mov qword [rel nafs_ledger_kitab_live], 0
    lea rdi, [rel nafs_ledger_kitab_debit]
    call nafs_ledger_seal
    test rax, rax
    jz .daftari_fault
    mov qword [rel nafs_ledger_safqa_debit], 12
    mov qword [rel nafs_ledger_safqa_credit], 12
    mov qword [rel nafs_ledger_safqa_live], 0
    lea rdi, [rel nafs_ledger_safqa_debit]
    call nafs_ledger_seal
    test rax, rax
    jz .daftari_fault
    xor eax, eax
    leave
    ret
.daftari_fault:
    mov rdi, [rel nafs_fault_code]
    call nafs_fault
    mov eax, 1
    leave
    ret

nafs_frame_switch:
    mov [rel nafs_frame], rdi
    ret

nafs_budget_set:
    mov [rel nafs_budget_cap], rdi
    mov qword [rel nafs_spent], 0
    mov qword [rel nafs_budget_ready], 1
    xor eax, eax
    ret

nafs_budget_check:
    cmp qword [rel nafs_budget_ready], 0
    je .budget_ok
    mov rax, [rel nafs_spent]
    add rax, rdi
    cmp rax, [rel nafs_budget_cap]
    jbe .budget_ok
    mov qword [rel nafs_fault_code], 3
    xor eax, eax
    ret
.budget_ok:
    mov eax, 1
    ret

nafs_ledger_debit:
    push rdi
    mov rdi, rsi
    call nafs_budget_check
    pop rdi
    test rax, rax
    jz .debit_fail
    add [rdi], rsi
    add [rdi + 16], rsi
    add [rel nafs_spent], rsi
    mov eax, 1
    ret
.debit_fail:
    xor eax, eax
    ret

nafs_ledger_credit:
    cmp rdx, 0
    je .credit_amount
    mov rax, [rdi]
    sub rax, [rdi + 8]
    add [rdi + 8], rax
    mov qword [rdi + 16], 0
    mov eax, 1
    ret
.credit_amount:
    add [rdi + 8], rsi
    cmp qword [rdi + 16], rsi
    jbe .credit_zero_live
    sub [rdi + 16], rsi
    jmp .credit_done
.credit_zero_live:
    mov qword [rdi + 16], 0
.credit_done:
    mov eax, 1
    ret

nafs_ledger_seal:
    mov rax, [rdi]
    cmp rax, [rdi + 8]
    jne .seal_fail
    cmp qword [rdi + 16], 0
    jne .seal_fail
    mov eax, 1
    ret
.seal_fail:
    mov qword [rel nafs_fault_code], 3
    xor eax, eax
    ret

nafs_fault:
    mov [rel nafs_fault_code], rdi
.fault_halt:
    hlt
    jmp .fault_halt

nafs_aletheia:
    test rdi, rdi
    jnz .aletheia_ok
    mov qword [rel nafs_fault_code], 1
    xor eax, eax
    ret
.aletheia_ok:
    mov eax, 1
    ret

nafs_kairos_tick:
    inc qword [rdi]
    mov rax, [rdi]
    cmp rax, [rdi + 8]
    jbe .tick_ok
    mov qword [rel nafs_fault_code], 3
    xor eax, eax
    ret
.tick_ok:
    mov eax, 1
    ret

nafs_operator_add:
    mov rax, [rel nafs_frame]
    cmp rax, 0
    jne .add_signed
    add rdi, rsi
    mov rax, rdi
    ret
.add_signed:
    lea rax, [rdi + rsi]
    ret

nafs_operator_div:
    test rsi, rsi
    jz .div_fault
    mov rax, rdi
    xor rdx, rdx
    div rsi
    ret
.div_fault:
    mov qword [rel nafs_fault_code], 1
    xor eax, eax
    ret

SECTION .rodata
nafs_ritual_name: db "daftari"
nafs_ritual_ontology: db "mudir"
nafs_source_name: db "examples/sharika_ledger.nafs"

SECTION .bss
ALIGN 8
nafs_frame: resq 1
nafs_budget: resq 1
nafs_budget_cap: resq 1
nafs_spent: resq 1
nafs_budget_ready: resq 1
nafs_fault_code: resq 1
nafs_result: resq 1
nafs_ledger_kitab_debit: resq 1
nafs_ledger_kitab_credit: resq 1
nafs_ledger_kitab_live: resq 1
nafs_ledger_safqa_debit: resq 1
nafs_ledger_safqa_credit: resq 1
nafs_ledger_safqa_live: resq 1
