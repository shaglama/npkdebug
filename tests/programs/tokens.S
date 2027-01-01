# a comment with "text" and $1
start:  mov $-5, %rax       # behind it
        .ascii "text \n"; nop
        lock cmpxchg %ebx, 8(%rdi,%rcx,4)
1:      jmp 1b // C has these too
