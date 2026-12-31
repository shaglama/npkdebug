// A program that a debugger comes to later: three threads that rest, until somebody sets `leave` or sends SIGUSR1.
#include <pthread.h>
#include <signal.h>
#include <stdio.h>
#include <sys/prctl.h>
#include <unistd.h>
volatile int leave, turns, woken;
static void wake(int n) { woken = n; }
static void *rest(void *arg)
{
    while (!leave)
        pause();
    return arg;
}
static int turn(int n)
{
    int more = n + 1;
    turns = more;
    pause();
    return more;
}
int main(void)
{
    pthread_t t[2];
    // Whoever wants to may trace it, also where only parents are allowed to
    prctl(PR_SET_PTRACER, PR_SET_PTRACER_ANY, 0, 0, 0);
    signal(SIGUSR1, wake);
    for (long i = 0; i < 2; i++)
        pthread_create(&t[i], 0, rest, (void *)i);
    puts("ready");
    fflush(stdout);
    for (int n = 0; !leave && !woken;)
        n = turn(n);
    return turns;
}
