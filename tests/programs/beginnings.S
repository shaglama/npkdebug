# Functions that begin in every way, and say nothing of their stack: what's known of it is in their first instructions.
    .globl main
    .text
f1:
    sub $0x28,%rsp
    nop
    add $0x28,%rsp
    ret
f2:
    endbr64
    sub $0x428,%rsp
    nop
    add $0x428,%rsp
    ret
f3:
    push %rbx
    sub $0x428,%rsp
    nop
    add $0x428,%rsp
    pop %rbx
    ret
f4:
    push %rbx
    sub $0x8,%rsp
    sub $0x8,%rsp
    nop
    add $0x10,%rsp
    pop %rbx
    ret
f5:
    push %r15
    push %rbp
    mov %rsp,%rbp
    push %rbx
    nop
    pop %rbx
    pop %rbp
    pop %r15
    ret
f6:
    push %rbp
    mov %rsp,%rbp
    push %rbx
    nop
    pop %rbx
    pop %rbp
    ret
f7:
    mov %edi,%eax
    push %rbx
    nop
    pop %rbx
    ret
f8:
    push %rbx
    mov %rsp,%rbx
    push %rcx
    nop
    pop %rcx
    pop %rbx
    ret
f9:
    push %rax
    push %rcx
    push %rsi
    nop
    add $0x18,%rsp
    ret
main:
    call f1
    call f2
    call f3
    call f4
    call f5
    call f6
    call f7
    call f8
    call f9
    xor %eax,%eax
    ret
.section .note.GNU-stack,"",@progbits
