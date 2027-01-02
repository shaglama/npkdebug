/* A program whose threads come by one place very often, for tests/made.py: conditions that the program works out itself.
 *
 *     counts [WORDS [ROUNDS]]
 *
 * WORDS are letters: t 16 threads do it, s a signal comes all the time, f a child does it too, and looks whether anything of a debugger is
 * in it, w goes on until somebody ends it. At the end it says what it has counted itself. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/time.h>
#include <sys/wait.h>
#include <unistd.h>

#define THREADS 16

struct node { long value; struct node *next; } nodes[3] = { { 1, nodes + 1 }, { 2, nodes + 2 }, { 3, 0 } };
long rounds = 50000;
volatile long hits[THREADS + 1][8], alarms;      /* one line of the cache for each, so they don't wait for each other */
volatile int over;
extern char __executable_start[], etext[];

__attribute__((noinline)) int work(long i, long who, struct node *n)
{
    hits[who][0] += i & 1;
    return (int)(i + who) + (n->next == 0);
}

static void rang(int signal) { (void)signal; alarms++; }
static void enough(int signal) { (void)signal; over = 1; }

static void *runs(void *p)
{
    long who = (long)p, sum = 0;
    for (long i = 0; i < rounds; i++)
        sum += work(i, who, &nodes[i % 3]);
    return (void *)sum;
}

/* Whether the code is what the file has, and no memory is there that nobody here asked for. */
static const char *looks(void)
{
    char line[512], path[512];
    unsigned long from, to, offset;
    char rights[8];
    FILE *f = fopen("/proc/self/maps", "r");
    const char *said = "clean";
    while (f && fgets(line, sizeof line, f)) {
        *path = 0;
        if (sscanf(line, "%lx-%lx %7s %lx %*s %*s %511s", &from, &to, rights, &offset, path) < 4 || rights[2] != 'x')
            continue;
        if (*path == 0)
            said = "with a page of somebody else";
        if (from <= (unsigned long)work && (unsigned long)work < to) {
            static char own[1 << 16];
            int fd = open("/proc/self/exe", O_RDONLY);
            unsigned long n = to - from < sizeof own ? to - from : sizeof own;
            if (pread(fd, own, n, (off_t)offset) <= 0 || memcmp(own, (char *)from, n) != 0)
                said = "with other code";
            close(fd);
        }
    }
    if (f)
        fclose(f);
    return said;
}

int main(int argc, char **argv)
{
    const char *words = argc > 1 ? argv[1] : "";
    long sum = 0, all = 0;
    if (argc > 2)
        rounds = atol(argv[2]);
    prctl(PR_SET_PTRACER, PR_SET_PTRACER_ANY);
    if (strchr(words, 's')) {
        struct sigaction a = { .sa_handler = rang };
        struct itimerval t = { { 0, 300 }, { 0, 300 } };
        sigaction(SIGALRM, &a, 0);
        setitimer(ITIMER_REAL, &t, 0);
    }
    if (strchr(words, 'w')) {
        signal(SIGTERM, enough);
        printf("here\n");
        fflush(stdout);
        while (!over) {
            sum += (long)runs((void *)1);
            usleep(1000);
        }
    }
    if (strchr(words, 't')) {
        pthread_t t[THREADS];
        for (long k = 0; k < THREADS; k++)
            pthread_create(&t[k], 0, runs, (void *)k);
        for (int k = 0; k < THREADS; k++) {
            void *p;
            pthread_join(t[k], &p);
            sum += (long)p;
        }
    } else if (!strchr(words, 'w'))
        sum = (long)runs(0);
    if (strchr(words, 'f')) {
        int status = 0;
        fflush(stdout);
        if (fork() == 0) {
            sum = (long)runs((void *)1);
            printf("the child is %s, and has %ld\n", looks(), sum);
            fflush(stdout);
            _exit(0);
        }
        while (wait(&status) < 0 && errno == EINTR)
            ;
        for (int i = 0; i < 1000; i++)
            work(i, THREADS, nodes);
    }
    for (int i = 0; i <= THREADS; i++)
        all += hits[i][0];
    signal(SIGALRM, SIG_IGN);
    printf("sum %ld hits %ld alarms %s, and it's %s\n", sum, all, alarms ? "some" : "none", looks());
    return 0;
}
