// Three threads that wait for each other at known places.
#include <pthread.h>
#include <stdio.h>
pthread_barrier_t gate;
pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
__thread int mine = 1;
int shared;
static void meet(void) { shared++; }
static void *work(void *arg)
{
    long number = (long)arg;
    mine = (int)number * 10;
    pthread_barrier_wait(&gate);
    pthread_barrier_wait(&gate);
    pthread_mutex_lock(&lock);
    shared += mine;
    pthread_mutex_unlock(&lock);
    pthread_barrier_wait(&gate);
    return 0;
}
int main(void)
{
    pthread_t t[2];
    pthread_barrier_init(&gate, 0, 3);
    for (long i = 0; i < 2; i++)
        pthread_create(&t[i], 0, work, (void *)(i + 1));
    pthread_barrier_wait(&gate);
    meet();
    pthread_barrier_wait(&gate);
    pthread_barrier_wait(&gate);
    for (int i = 0; i < 2; i++)
        pthread_join(t[i], 0);
    printf("shared %d\n", shared);
    return 0;
}
