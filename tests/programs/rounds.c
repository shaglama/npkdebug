// A loop that leaves nothing in memory to say how often it went round: only a register knows that. A signal comes in one of the rounds,
// and when a recording is played it has to come in the same one. Each round is long, so that there are few, and the signal
// leaves time to get there, also for who goes from one instruction to the next on a busy machine (WP-47).
#include <signal.h>
#include <sys/time.h>

static volatile int rang;
static void rings(int s) { rang = s; }
int main(void)
{
    struct itimerval once = {{0, 0}, {0, 120000}};
    register unsigned long rounds __asm__("rbx") = 0;
    signal(SIGALRM, rings);
    setitimer(ITIMER_REAL, &once, 0);
    __asm__ volatile("mov $0, %%ebx\n1: .rept 3000\n\tpause\n\t.endr\n\tinc %0\n\tcmpl $0, %1\n\tje 1b" : "+r"(rounds) : "m"(rang) : "cc");
    return rounds == 0;
}
