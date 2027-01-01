// A function whose stack begins at a multiple of 64, whatever its caller's was. At its end the compiler's rules still look for the
// caller's registers by way of %rbp, which has its old value again by then.
#include <string.h>

struct wide {
    _Alignas(64) unsigned char bytes[64];
};

__attribute__((noinline)) long filled(void *at, long with)
{
    memset(at, (int)with, 64);
    return ((unsigned char *)at)[3];
}

__attribute__((noinline)) long aligned(long size, long times, long factor, long more)
{
    struct wide w;
    char room[size + 64];
    long sum = filled(&w, size) + filled(room, times);

    for (long i = 0; i < times; i++)
        sum += filled(&w, i) * factor + more;
    return sum + w.bytes[1];
}

int main(void)
{
    long sum = 0;

    for (long i = 1; i < 4; i++)
        sum += aligned(i, 2, sum, i * 3);
    return sum == 0;
}
