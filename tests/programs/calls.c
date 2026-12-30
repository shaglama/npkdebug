// Functions that call each other: a stack to look at, places to stop, steps to take.
#include <stdio.h>
struct pair { long a, b; };
struct large { int n[10]; };
int total;
static int leaf(int n)
{
    int doubled = n * 2;
    total += doubled;
    return doubled;
}
int down(int depth, const char *why)
{
    int below;
    if (depth == 0)
        return leaf(7);
    below = down(depth - 1, why);
    return below + 1;
}
struct pair two(long x) { struct pair p = {x, x + 1}; return p; }
struct large many(int x) { struct large l = {{x, x + 1}}; return l; }
double half(double x) { return x / 2; }
void nothing(void) { total++; }
static inline __attribute__((always_inline)) int inlined(int q)
{
    int inside = q + 100;
    total += inside;
    return inside;
}
int main(int argc, char **argv)
{
    int i, sum = 0;
    for (i = 0; i < 5; i++)
        sum += leaf(i);
    sum += down(3, "because");
    struct pair p = two(5);
    struct large l = many(6);
    double h = half(5);
    nothing();
    sum += inlined(argc);
    printf("sum %d, %ld, %d, %g, %s\n", sum, p.b, l.n[1], h, argc > 1 ? argv[1] : "no argument");
    fflush(stdout);
    return 3;
}
