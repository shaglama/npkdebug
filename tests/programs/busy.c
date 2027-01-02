// A program that does many things at once and counts itself whether all of them went right (tests/stress.py).
#include <pthread.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/time.h>
#include <sys/wait.h>
#include <unistd.h>
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static int passed, odd;
static volatile int heard, leave;
static unsigned long total, rounds;
static volatile unsigned long watched;
static void pass(long n)
{
    pthread_mutex_lock(&lock);
    passed++;
    odd += n & 1;
    pthread_mutex_unlock(&lock);
}
static void *come_and_go(void *arg)
{
    pass((long)arg);
    return 0;
}
static void threads(void)
{
    pthread_t t[8];
    for (long wave = 0; wave < 25; wave++) {
        for (long i = 0; i < 8; i++)
            pthread_create(&t[i], 0, come_and_go, (void *)(wave * 8 + i));
        for (long i = 0; i < 8; i++)
            pthread_join(t[i], 0);
    }
    printf("passed %d odd %d\n", passed, odd);
}
static void hear(int n) { heard++; }
static void stop(int n) { leave = 1; }
static unsigned long one_round(void)
{
    unsigned long x = 1;
    for (int i = 0; i < 200; i++)
        x = x * 6364136223846793005ul + i;
    return x;
}
static void *add_up(void *arg)
{
    unsigned long sum = 0, n = 0;
    while (!leave) {
        sum += one_round();
        n++;
    }
    pthread_mutex_lock(&lock);
    total += sum;
    rounds += n;
    watched++;
    pthread_mutex_unlock(&lock);
    return 0;
}
static void sums(void)
{
    pthread_t t[2];
    signal(SIGTERM, stop);
    printf("one %lu\n", one_round());
    fflush(stdout);
    for (long i = 0; i < 2; i++)
        pthread_create(&t[i], 0, add_up, 0);
    add_up(0);
    for (long i = 0; i < 2; i++)
        pthread_join(t[i], 0);
    printf("rounds %lu total %lu watched %lu\n", rounds, total, watched);
}
static void steps(void)
{
    int even = 0;
    signal(SIGUSR1, hear);
    for (int i = 0; i < 100; i++) {
        even += i;
        odd += i * 2;
        passed++;
    }
    printf("even %d odd %d passed %d heard %s\n", even, odd, passed, heard ? "some" : "none");
}
// Signals come so quickly that a debugger hardly gets to anything else. After many of them it's over, for a slow one
static void often(int microseconds)
{
    struct itimerval t = { { 0, microseconds }, { 0, microseconds } };
    setitimer(ITIMER_REAL, &t, 0);
}
static void hear_much(int n)
{
    if (++heard == 5000)
        often(0);
}
static void storm(void)
{
    signal(SIGALRM, hear_much);
    often(50);
    for (int i = 0; i < 100; i++)
        passed += i;
    often(0);
    printf("passed %d heard %s\n", passed, heard ? "some" : "none");
}
static int in_child(int n) { return n % 50 + 1; }
static void breed(char *program)
{
    int good = 0, status;
    char words[16];
    for (int i = 0; i < 100; i++) {
        pid_t child = i % 3 == 2 ? vfork() : fork();
        if (child == 0) {
            if (i % 3) {
                snprintf(words, sizeof words, "%d", i);
                execl(program, program, "child", words, (char *)0);
            }
            _exit(in_child(i));
        }
        waitpid(child, &status, 0);
        good += WIFEXITED(status) && WEXITSTATUS(status) == i % 50 + 1;
    }
    printf("good %d\n", good);
}
// Each child makes the next one, and its answer comes back through all of them.
static int line_of(int left)
{
    int status;
    if (left == 0)
        return 7;
    pid_t child = fork();
    if (child == 0)
        _exit(line_of(left - 1));
    waitpid(child, &status, 0);
    return WEXITSTATUS(status);
}
int main(int argc, char **argv)
{
    char *what = argc > 1 ? argv[1] : "sums";
    prctl(PR_SET_PTRACER, PR_SET_PTRACER_ANY, 0, 0, 0);
    if (!strcmp(what, "threads"))
        threads();
    if (!strcmp(what, "sums"))
        sums();
    if (!strcmp(what, "steps"))
        steps();
    if (!strcmp(what, "storm"))
        storm();
    if (!strcmp(what, "breed"))
        breed(argv[0]);
    if (!strcmp(what, "child"))
        return in_child(atoi(argv[2]));
    if (!strcmp(what, "line"))
        return line_of(atoi(argv[2]));
    return 0;
}
