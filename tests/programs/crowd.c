// Threads that come by the same place again and again. In front of it is an instruction that takes long and isn't interrupted, so whoever is
// stopped meanwhile stands right at that place without having come by it.
#include <pthread.h>
#include <stdio.h>
static volatile int counts[4];
static void *work(void *count)
{
    for (int i = 0; i < 1000; i++) {
        unsigned a = 0, b, c = 0, d;
        __asm__ volatile("cpuid\n\tcpuid\n\tcpuid" : "+a"(a), "=b"(b), "+c"(c), "=d"(d));
        ++*(volatile int *)count;
    }
    return 0;
}
int main(void)
{
    pthread_t all[4];
    for (int i = 0; i < 4; i++)
        pthread_create(&all[i], 0, work, (void *)&counts[i]);
    for (int i = 0; i < 4; i++)
        pthread_join(all[i], 0);
    printf("passed %d\n", counts[0] + counts[1] + counts[2] + counts[3]);
    return 0;
}
