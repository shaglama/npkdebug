// So much happens here that no question about it is answered at once: tests/logged.py sees whether somebody who can't wait gets free.
#include <stdio.h>
#include <unistd.h>

static volatile long total, rounds;

static void round_over(void) { rounds++; getpid(); }

int main(void)
{
    for (long i = 1; i <= 3000000; i++) {
        total += i;
        if (i % 100000 == 0)
            round_over();
    }
    printf("%ld in %ld rounds\n", total, rounds);
    return 0;
}
