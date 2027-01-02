// Timers whose signals have the same number and values of their own. They come one shortly after the other while it computes. How
// often it went round is only in memory, where it was 0 at first (WP-47).
#include <signal.h>
#include <time.h>

volatile int words, rounds;
static void brings(int s, siginfo_t *i, void *c) { words = words * 10 + i->si_value.sival_int; }
int main(void)
{
    struct sigaction a = {.sa_sigaction = brings, .sa_flags = SA_SIGINFO};
    timer_t timers[5];
    struct itimerspec when = {};
    sigaction(SIGRTMIN + 1, &a, 0);
    for (int i = 0; i < 5; i++) {
        struct sigevent e = {.sigev_notify = SIGEV_SIGNAL, .sigev_signo = SIGRTMIN + 1, .sigev_value.sival_int = i + 1};
        timer_create(CLOCK_MONOTONIC, &e, &timers[i]);
    }
    for (int i = 0; i < 5; i++) {
        when.it_value.tv_nsec = (i * 2 + 60) * 1000000;
        timer_settime(timers[i], 0, &when, 0);
    }
    while (words < 10000)
        __asm__ volatile(".rept 3000\n\tpause\n\t.endr\n\tincl %0" : "+m"(rounds) : : "cc");
    return words != 12345;
}
