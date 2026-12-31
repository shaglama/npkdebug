// Arrays and structures with more bytes than `max-value-size` lets a debugger read at once.
#include <string.h>
struct point { int x, y; };
struct large { int first; char body[70000]; int last; };
struct small { int first; char body[60000]; int last; };
char big[70000]; int numbers[20000]; struct point points[10000]; struct large one; struct small two; int grid[300][300]; double reals[8192], more[8193];
struct small many[3];
struct large *lead = &one;
int main(void)
{
    strcpy(big, "hello"); strcpy(big + 65530, "0123456789");
    for (int i = 0; i < 20000; i++) numbers[i] = i / 1000;
    for (int i = 0; i < 10000; i++) points[i].x = i / 5000;
    for (int i = 0; i < 90000; i++) grid[i / 300][i % 300] = i / 45000;
    one.first = 1; one.last = 2; two.first = 3; two.last = 4;
    return big[1] + numbers[1];
}
