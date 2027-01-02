// Signals that have waited come all at once, right behind the system call that lets them in. Two of them have the same number and come with
// words of their own (WP-47).
#define _GNU_SOURCE
#include <signal.h>
#include <sys/syscall.h>
#include <unistd.h>

volatile int order, words;
static void comes(int s) { order = order * 10 + (s == SIGUSR1 ? 1 : 2); }
static void brings(int s, siginfo_t *i, void *c)
{
    order = order * 10 + 3;
    words = words * 10 + i->si_value.sival_int;
}
int main(void)
{
    sigset_t some;
    struct sigaction a = {.sa_sigaction = brings, .sa_flags = SA_SIGINFO};
    sigemptyset(&some);
    sigaddset(&some, SIGUSR1);
    sigaddset(&some, SIGUSR2);
    sigaddset(&some, SIGRTMIN + 1);
    signal(SIGUSR1, comes);
    signal(SIGUSR2, comes);
    sigaction(SIGRTMIN + 1, &a, 0);
    sigprocmask(SIG_BLOCK, &some, 0);
    for (int i = 1; i < 3; i++)
        sigqueue(getpid(), SIGRTMIN + 1, (union sigval){.sival_int = i + 3});
    raise(SIGUSR2);
    raise(SIGUSR1);
    long gave = SYS_rt_sigprocmask;
    register long size __asm__("r10") = 8;
    __asm__ volatile("asks: syscall\nlets_in: nop" : "+a"(gave) : "D"((long)SIG_UNBLOCK), "S"(&some), "d"(0L), "r"(size) : "rcx", "r11", "memory");
    return gave != 0 || order == 0;
}
