// Keeps what a processor leaves behind when it saves its wide registers: a word that says which parts are there, and a bit of it is now this
// way and now that. Nobody reads it, so a recording is the same for all that. Then it comes by one place again and again, where nothing but
// a variable says how often, and after that a signal comes while it counts (WP-47).
#include <signal.h>
#include <sys/time.h>

volatile unsigned long saved[64];
volatile int times, rang;
static void rings(int s) { rang = s; }
static void saves(void)
{
    for (int i = 0; i < 64; i++) {
        unsigned long number;
        __asm__ volatile("1: rdrand %0\n\tjnc 1b" : "=r"(number) : : "cc");
        saved[i] = i < 63 ? 3 | (number & 4) : 3;                    // no register has the last one
        number = 0;
    }
}
int main(void)
{
    struct itimerval once = {{0, 0}, {0, 25000}};
    register unsigned long rounds __asm__("rbx") = 0;
    saves();
    __asm__ volatile("test %%esp, %%esp\ncomes_by: nop\n\taddl $1, %0\n\tcmpl $5, %0\n\tje 1f\n\ttest %%esp, %%esp\n\tjmp comes_by\n1:" : "+m"(times) : : "cc");
    signal(SIGALRM, rings);
    setitimer(ITIMER_REAL, &once, 0);
    saves();
    __asm__ volatile("mov $0, %%ebx\n1: .rept 3000\n\tpause\n\t.endr\n\tinc %0\n\tcmpl $0, %1\n\tje 1b" : "+r"(rounds) : "m"(rang) : "cc");
    return rounds == 0;
}
