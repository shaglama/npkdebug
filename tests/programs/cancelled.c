// A thread that's told to end, which the C library does by a signal of its own.
#include <pthread.h>
#include <stdio.h>
#include <unistd.h>
static void *waits(void *arg) { pause(); return arg; }
int main(void)
{
    pthread_t t;
    void *how = 0;
    pthread_create(&t, 0, waits, 0);
    pthread_cancel(t);
    pthread_join(t, &how);
    printf("%s\n", how == PTHREAD_CANCELED ? "cancelled" : "returned");
    return 0;
}
