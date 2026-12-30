// The first thread leaves, and the others go on without it.
#include <pthread.h>
#include <unistd.h>
int done;
pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static void count(int n)
{
    pthread_mutex_lock(&lock);
    done += n;
    pthread_mutex_unlock(&lock);
}
static void *work(void *arg)
{
    usleep(20000 * (long)arg);
    count(1);
    return 0;
}
int main(void)
{
    pthread_t t;
    for (long i = 1; i < 4; i++)
        pthread_create(&t, 0, work, (void *)i);
    pthread_exit(0);
}
