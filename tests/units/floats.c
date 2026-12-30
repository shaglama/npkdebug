/* What the processor and the C library make of the lines that floats.npk gets too: see there. */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void bits(const void *number, size_t size)
{
    unsigned char all[16] = {0};
    memcpy(all, number, size);
    for (int i = 15; i >= 0; i--)
        printf("%02x", all[i]);
    putchar(' ');
}

static void rest(int compared, long double first)
{
    printf(" %d %ld\n", compared, fabsl(first) > 0x1p62L || isnan(first) ? 0 : (long)first);
}

#define TRY(TYPE, READ, SIZE, FORMAT, DIGITS, WIDER)                                       \
    {                                                                                      \
        TYPE a = READ(p, 0), b = READ(q, 0);                                               \
        TYPE r = *op == '+' ? a + b : *op == '-' ? a - b : *op == '*' ? a * b : a / b;     \
        bits(&a, SIZE), bits(&b, SIZE), bits(&r, SIZE);                                    \
        printf(FORMAT, DIGITS, (WIDER)r, (WIDER)r, (WIDER)r);                              \
        rest(isnan(a) || isnan(b) ? 2 : a < b ? -1 : a > b, a);                            \
    }

int main(int argc, char **argv)
{
    char kind[4], p[400], q[400], op[4];
    FILE *f = fopen(argv[argc - 1], "r");
    while (f && fscanf(f, "%3s %399s %399s %3s", kind, p, q, op) == 4)
        switch (*kind) {
        case 's': TRY(float, strtof, 4, "%.*g %.3f %.5e", 9, double) break;
        case 'd': TRY(double, strtod, 8, "%.*g %.3f %.5e", 17, double) break;
        case 'x': TRY(long double, strtold, 10, "%.*Lg %.3Lf %.5Le", 21, long double) break;
        }
    return 0;
}
