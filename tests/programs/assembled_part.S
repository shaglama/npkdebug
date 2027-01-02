# Functions and a number that only the assembler knows of: its debug information says where they are, and not what they give back.
	.text
	.globl	seven
	.type	seven, @function
seven:
	movl	$7, %eax
	ret
	.size	seven, .-seven
	.weak	also_seven
	.set	also_seven, seven
	.globl	plus
	.type	plus, @function
plus:
	leal	(%rdi,%rsi), %eax
	ret
	.size	plus, .-plus
	.type	own, @function
own:
	movl	$1, %eax
	ret
	.size	own, .-own
	.globl	untyped
untyped:
	movl	$2, %eax
	ret
	.data
	.globl	cell
	.type	cell, @object
	.size	cell, 4
cell:	.long	5
	.section .note.GNU-stack,"",@progbits
