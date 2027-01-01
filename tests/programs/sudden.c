// Signals that come amid a line of the program itself, for no function of the C library is around the system call: one that the
// program has sent to itself, and one that it ignores while it waits, or handles with an argument.
#include <signal.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>

static volatile int seen;
static void handler(int n)
{
    seen += n;
}
static long asks(long number, long first, long second)
{
    __asm__ volatile("syscall" : "+a"(number) : "D"(first), "S"(second) : "rcx", "r11", "memory");
    return number;
}
int main(int argc, char **argv)
{
    long gave, me = getpid();
    signal(SIGUSR1, handler);
    signal(SIGALRM, argc > 1 ? handler : SIG_IGN);
    int before = 1;
    __asm__ volatile("syscall" : "=a"(gave) : "0"(62L), "D"(me), "S"((long)SIGUSR1) : "rcx", "r11", "memory");
    before += seen;
    struct itimerval soon = {{0, 0}, {0, 100000}};
    struct timespec rest = {0, 250000000};
    setitimer(ITIMER_REAL, &soon, 0);
    gave += asks(35, (long)&rest, 0);
    seen++;
    return before - 11 + (int)gave;
}
