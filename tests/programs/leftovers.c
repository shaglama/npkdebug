// Asks the processor for numbers that no recording has, and leaves them where nobody reads them: below the stack, with a parameter also in
// a variable, and with two parameters they're how it ends (WP-47).
volatile int rounds;
volatile unsigned long unread;
__attribute__((noinline)) static unsigned long chance(void)
{
    unsigned long number;
    __asm__ volatile("1: rdrand %0\n\tjnc 1b" : "=r"(number) : : "cc");
    return number;
}
__attribute__((noinline)) static void leaves(int more)              // a function may use 128 bytes below its stack, so those count
{
    volatile char between[256];
    between[0] = 1;
    unsigned long number = chance();
    if (more)
        unread = number;
    number = 0;
    rounds += between[0];
}
int main(int argc, char **argv)
{
    for (int i = 0; i < 5; i++)
        leaves(argc > 1);
    rounds *= 2;
    return argc > 2 ? (int)chance() : rounds;
}
