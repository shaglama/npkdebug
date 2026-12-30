// A handler that comes amid a line, and one that comes amid another handler.
#define _GNU_SOURCE
#include <signal.h>
#include <stdio.h>
#include <ucontext.h>
volatile int seen;
static void inner(int n) { seen += n; }
static void outer(int n, siginfo_t *s, void *u)
{
    ucontext_t *c = u;
    c->uc_mcontext.gregs[REG_RIP] += 2;
    seen += s->si_signo == n;
    raise(SIGUSR1);
    seen++;
}
static int amid(int a)
{
    int b = a * 2; __asm__("ud2"); b += seen;
    __asm__("ud2");
    return b;
}
int main(void)
{
    struct sigaction s = {0};
    s.sa_sigaction = outer;
    s.sa_flags = SA_SIGINFO;
    sigaction(SIGILL, &s, 0);
    signal(SIGUSR1, inner);
    int x = amid(3);
    printf("%d %d\n", x, seen);
    return 0;
}
