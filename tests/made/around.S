/* What's around the cells of tests/made.py: all registers go in, one cell runs, and all that's left is kept. */
        .text
        .globl enter, back, away, pads
        .type enter, @function
enter:  push %rbx
        push %rbp
        push %r12
        push %r13
        push %r14
        push %r15
        mov %rsp, own(%rip)
        mov %rdi, goes(%rip)
        mov vectors_mask(%rip), %eax
        xor %edx, %edx
        xrstor64 vectors_in(%rip)
        push regs_in+128(%rip)
        popfq
        mov regs_in(%rip), %rax
        mov regs_in+8(%rip), %rcx
        mov regs_in+16(%rip), %rdx
        mov regs_in+24(%rip), %rbx
        mov regs_in+32(%rip), %rsp
        mov regs_in+40(%rip), %rbp
        mov regs_in+48(%rip), %rsi
        mov regs_in+56(%rip), %rdi
        mov regs_in+64(%rip), %r8
        mov regs_in+72(%rip), %r9
        mov regs_in+80(%rip), %r10
        mov regs_in+88(%rip), %r11
        mov regs_in+96(%rip), %r12
        mov regs_in+104(%rip), %r13
        mov regs_in+112(%rip), %r14
        mov regs_in+120(%rip), %r15
        jmp *goes(%rip)
back:   mov %rax, regs_out(%rip)
        mov %rcx, regs_out+8(%rip)
        mov %rdx, regs_out+16(%rip)
        mov %rbx, regs_out+24(%rip)
        mov %rsp, regs_out+32(%rip)
        mov %rbp, regs_out+40(%rip)
        mov %rsi, regs_out+48(%rip)
        mov %rdi, regs_out+56(%rip)
        mov %r8, regs_out+64(%rip)
        mov %r9, regs_out+72(%rip)
        mov %r10, regs_out+80(%rip)
        mov %r11, regs_out+88(%rip)
        mov %r12, regs_out+96(%rip)
        mov %r13, regs_out+104(%rip)
        mov %r14, regs_out+112(%rip)
        mov %r15, regs_out+120(%rip)
        lea stack_end(%rip), %rsp
        pushfq
        popq regs_out+128(%rip)
away:   cld
        mov vectors_mask(%rip), %eax
        xor %edx, %edx
        xsave64 vectors_out(%rip)
        fninit
        ldmxcsr plain(%rip)
        mov own(%rip), %rsp
        pop %r15
        pop %r14
        pop %r13
        pop %r12
        pop %rbp
        pop %rbx
        ret
        .size enter, . - enter

/* Where jumps and calls may lead to. The flags stay as they are. */
        .balign 4096
        .type pads, @function
pads:
        .set k, 0
        .rept 16
        .balign 16
        movq $k, pad(%rip)
        jmp back
        .set k, k + 1
        .endr
        .size pads, . - pads
        .balign 4096

        .section .rodata
plain:  .long 0x1f80
        .bss
        .balign 64
        .globl regs_in, regs_out, pad, vectors_in, vectors_out, vectors_mask, stack_end
vectors_in:  .skip 4096
vectors_out: .skip 4096
        .skip 4096
stack_end:
regs_in:  .skip 136
regs_out: .skip 144
pad:    .skip 8
own:    .skip 8
goes:   .skip 8
vectors_mask: .skip 4
        .section .note.GNU-stack, "", @progbits
