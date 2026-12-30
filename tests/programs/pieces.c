/* Functions that the compiler folds in and then takes apart, so that one of them lies in several pieces. */
#include <stdio.h>
#include <stdlib.h>

static inline int checked(int value, int limit)
{
    int half = value / 2;
    if (__builtin_expect(value > limit, 0)) {
        fprintf(stderr, "%d is more than %d\n", value, limit);
        exit(2);
    }
    if (half & 1)
        half += atoi("3");
    return half;
}

int __attribute__((noinline)) twice(int a, int b)
{
    int first = checked(a, 1000);
    puts("between");
    int second = checked(b, 2000);
    return first * second;
}

int __attribute__((noinline)) once(int a)
{
    for (int i = 0; i < a; i++) {
        int c = checked(i, 50);
        if (c > 10)
            printf("%d\n", c);
    }
    return a;
}

int main(int argc, char **argv)
{
    (void)argv;
    return twice(argc * 6, argc * 8) + once(argc * 3) - 14;
}
