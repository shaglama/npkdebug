/* Compiled with -O2: variables that are in a register, in pieces, only a number, or gone. */
#include <stdio.h>

struct s { int a; int b[2]; };
__attribute__((noinline)) int f(int x, double y, struct s st)
{
    int gone = x * 3;
    int arr[2] = {x, 5};
    const int five = 5;
    char c = x;
    struct s in = {x, {1, 2}};
    int k = 0;
    for (int i = 0; i < x; i++)
        k += i * arr[1];
    printf("%d\n", k);
    return k + x + (int)y + st.a;
}
int main(int argc, char **argv)
{
    struct s q = {argc, {2, 3}};
    return f(argc, 2.5, q) & 1;
}
