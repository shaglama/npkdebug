/* The kernel writes into a variable, and the next place that anybody can stop at is right behind that call. */
#include <unistd.h>

int value;

int main(void)
{
    int ends[2], sent[2] = { 5, 7 };
    long n;

    if (pipe(ends) != 0 || write(ends[1], sent, sizeof sent) != sizeof sent)
        return 1;
    value = 1;
    __asm__ volatile("syscall\n.globl once\nonce: nop" : "=a"(n) : "0"(0L), "D"((long)ends[0]), "S"(&value), "d"(4L) : "rcx", "r11", "memory");
    __asm__ volatile("syscall\n.globl twice\ntwice: nop" : "=a"(n) : "0"(0L), "D"((long)ends[0]), "S"(&value), "d"(4L) : "rcx", "r11", "memory");
    value++;
    return value == 8 ? 0 : 1;
}
