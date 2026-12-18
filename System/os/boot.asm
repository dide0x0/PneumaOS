extern kmain
BITS 32

MAGIC equ 0x1BADB002
FLAGS equ 0x00000003
CHECKSUM equ -(MAGIC + FLAGS)

section .multiboot
align 4
    dd MAGIC
    dd FLAGS
    dd CHECKSUM

section .bss
align 16
stack_bottom:
    resb 16384
stack_top:

section .text
global _start
_start:
    mov edi, eax
    mov esi, ebx
    mov esp, stack_top

    call kmain

.halt:
    hlt
    jmp .halt
