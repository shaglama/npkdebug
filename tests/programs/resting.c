// Three threads, of which two rest in a system call whenever anybody looks: what's said of them doesn't depend on the moment.
#define _GNU_SOURCE
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
static __thread int mine = 1;
static volatile int tasks[3];
static void *rest(void *arg)
{
    long number = (long)arg;
    mine = (int)number * 10;
    tasks[number] = gettid();
    for (;;)
        pause();
    return arg;
}
// Whether the kernel says that a thread sleeps.
static int rests(int task)
{
    char text[200] = "";
    if (!task)
        return 0;
    sprintf(text, "/proc/self/task/%d/stat", task);
    FILE *f = fopen(text, "r");
    if (!f)
        return 0;
    if (!fgets(text, sizeof text, f))
        text[0] = 0;
    fclose(f);
    char *behind = strrchr(text, ')');
    return behind && behind[2] == 'S';
}
static int look(int step)
{
    int doubled = step * 2;
    return doubled;
}
int main(void)
{
    pthread_t t[2];
    for (long i = 0; i < 2; i++)
        pthread_create(&t[i], 0, rest, (void *)(i + 1));
    while (!rests(tasks[1]) || !rests(tasks[2]))
        usleep(1000);
    int sum = look(1);
    sum += look(2);
    printf("%d\n", sum);
    return 0;
}
