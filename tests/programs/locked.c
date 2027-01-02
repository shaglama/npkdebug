// Threads that wait for each other. The first one looks until all others rest, and then calls `settled`.
#define _GNU_SOURCE
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
struct account { pthread_mutex_t lock; long money; };
static struct account ours, theirs;
static pthread_mutex_t alone = PTHREAD_MUTEX_INITIALIZER;
static pthread_rwlock_t book = PTHREAD_RWLOCK_INITIALIZER;
static pthread_barrier_t both;
static pthread_t circle[2];
static volatile int tasks[6];
static void move(struct account *from, struct account *to)
{
    pthread_mutex_lock(&from->lock);
    pthread_barrier_wait(&both);
    pthread_mutex_lock(&to->lock);
}
static void *there(void *arg) { tasks[0] = gettid(); move(&ours, &theirs); return arg; }
static void *back(void *arg) { tasks[1] = gettid(); move(&theirs, &ours); return arg; }
static void *twice(void *arg)
{
    tasks[2] = gettid();
    pthread_mutex_lock(&alone);
    pthread_mutex_lock(&alone);
    return arg;
}
static void *waits_for_end(void *arg) { tasks[3] = gettid(); pthread_join(circle[0], 0); return arg; }
static void *leaves(void *arg) { pthread_rwlock_wrlock(&book); return arg; }
static void *reads(void *arg) { tasks[4] = gettid(); pthread_rwlock_rdlock(&book); return arg; }
static int rests(int task)
{
    char text[200] = "", *behind;
    if (!task)
        return 0;
    sprintf(text, "/proc/self/task/%d/stat", task);
    FILE *f = fopen(text, "r");
    text[0] = 0;
    fgets(text, sizeof text, f);
    fclose(f);
    behind = strrchr(text, ')');
    return behind && behind[2] == 'S';
}
static void wait_for(int first, int last)
{
    for (int i = first; i <= last; i++)
        while (!rests(tasks[i]))
            usleep(1000);
    usleep(20000);
}
static void settled(void) { }
int main(int argc, char **argv)
{
    pthread_t t;
    settled();
    pthread_barrier_init(&both, 0, 2);
    pthread_create(&circle[0], 0, there, 0);
    pthread_create(&circle[1], 0, back, 0);
    wait_for(0, 1);
    settled();
    pthread_create(&t, 0, twice, 0);
    pthread_create(&t, 0, waits_for_end, 0);
    wait_for(2, 3);
    settled();
    pthread_create(&t, 0, leaves, 0);
    pthread_join(t, 0);
    pthread_create(&t, 0, reads, 0);
    wait_for(4, 4);
    settled();
    if (argc > 1) {
        puts(argv[1]);
        fflush(stdout);
        pthread_join(circle[0], 0);
    }
    return 0;
}
