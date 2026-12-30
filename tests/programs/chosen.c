// A function that's chosen when the program starts, by itself and by the C library.
#include <stdio.h>
#include <string.h>
static int by_adding(int a, int b)
{
    int sum = a;
    while (b-- > 0)
        sum++;
    return sum;
}
static int by_machine(int a, int b) { return a + b; }
static int (*choose(void))(int, int)
{
    return sizeof(long) == 8 ? by_machine : by_adding;
}
int plus(int a, int b) __attribute__((ifunc("choose")));
int main(int argc, char **argv)
{
    int n = plus(argc, 2);
    n += plus(n, 3);
    n += (int)strlen(argv[0]) > 0;
    printf("%d\n", n);
    return by_adding(n, 1) == 0;
}
