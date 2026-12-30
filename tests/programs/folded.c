// Functions that are folded into others, once, twice and into each other, and one that also has code of its own.
#include <stdio.h>
#define FOLD static inline __attribute__((always_inline))
#define APART __attribute__((noinline))
volatile int sink;
FOLD int inner(int a)
{
    sink = a;
    return a * 3;
}
FOLD int middle(int a)
{
    int q = a + 1;
    sink = inner(q);
    return q;
}
static inline int both(int n) { sink = n; if (n > 100) puts("much"); return n + sink; }
int (*volatile kept)(int) = both;
static int alone(int a) { return a + 2; }
APART int first(int a) { sink = 1; puts("x");
    int r = inner(a);
    puts("y");
    r += middle(a);
    return r + 2;
}
APART int second(int a) {
    return inner(a) + 1; }
APART int again(int depth)
{
    if (depth == 0)
        return middle(depth);
    return again(depth - 1) + both(depth);
}
int main(int c, char **v)
{
    int z = first(c);
    z += second(c);
    z += again(3) + kept(c) + alone(c);
    return middle(z) > 100;
}
