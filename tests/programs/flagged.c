// Uses the processor's trap flag itself: it looks at its flags, then it sets that flag for some instructions, and it counts its traps. Then it runs into two
// traps that it has in its code.
#include <signal.h>
#include <stdio.h>
#include <unistd.h>
static volatile int traps;
static unsigned long seen;
static void trapped(int s) { traps++; }
int main(void)
{
    signal(SIGTRAP, trapped);
    for (int i = 0; i < 3; i++) {
        unsigned long flags;
        __asm__ volatile("pushfq\n\tpopq %0\n\tpushq %0\n\tpopfq\n\tnop" : "=r"(flags) : : "cc");
        seen |= flags;
        getppid();
    }
    printf("the flag was %s\n", seen & 0x100 ? "set" : "clear");
    fflush(stdout);
    __asm__ volatile("pushfq\n\torl $0x100, (%%rsp)\n\tpopfq\n\tnop\n\tnop\n\tnop\n\tpushfq\n\tandl $~0x100, (%%rsp)\n\tpopfq" : : : "cc", "memory");
    int first = traps;
    __asm__ volatile("int3");
    __asm__ volatile("int3");
    printf("%d traps, and then %d\n", first, traps);
    return 0;
}
