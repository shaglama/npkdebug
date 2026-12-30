# A program without the C library: single instructions, registers, no debug information but lines.
    .globl _start, message, spot
    .text
_start:
    mov $1, %eax
    mov $1, %edi
    lea message(%rip), %rsi
    mov $6, %edx
    syscall
    xor %ebx, %ebx
again:
    inc %rbx
    cmp $3, %rbx
    jne again
    call spot
    mov %ebx, %edi
    mov $60, %eax
    syscall
spot:
    pcmpeqd %xmm1, %xmm1
    pxor %xmm0, %xmm0
    aesenc %xmm1, %xmm0
    ret
    .section .rodata
message: .ascii "hello\n"
    .section .note.GNU-stack,"",@progbits
