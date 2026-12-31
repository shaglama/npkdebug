; For npkasm: a loop, functions with and without a frame, one that ends with a jump, a macro, and data of each size.
        default rel
        global  main
        extern  puts

%macro  twice 1
        lea     %1, [%1 + %1]
%endmacro

section .data
count:  dd      0
table:  dq      1, 2, 3, 5, 8
short_: dw      0x1234
name:   db      "squares", 0
real:   dq      2.5

section .bss
sums:   resq    5

section .text
main:
        push    rbx
        xor     ebx, ebx
.next:  mov     edi, ebx
        call    square
        lea     rcx, [sums]
        mov     [rcx + rbx*8], rax
        inc     dword [count]
        inc     ebx
        cmp     ebx, 5
        jl      .next
        lea     rdi, [name]
        call    puts wrt ..plt
        mov     edi, 3
        call    doubled
        movsd   xmm0, [real]
        addsd   xmm0, xmm0
        xor     eax, eax
        pop     rbx
        ret

square:
        push    rbp
        mov     rbp, rsp
        sub     rsp, 16
        mov     [rbp - 4], edi
        lea     rcx, [table]
        mov     eax, [rbp - 4]
        mov     rax, [rcx + rax*8]
        imul    rax, rax
        leave
        ret

doubled:
        twice   edi
        jmp     square
