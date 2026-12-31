// The linker leaves out what nobody needs, and the debug information goes on telling of it.
#include <stdio.h>
int kept_number = 3;
int dropped_number = 4;
int dropped(int n)
{
    int twice = n * 2;
    return twice + dropped_number;
}
static int inner(int n) { return n + 1; }
int also_dropped(int n)
{
    return dropped(n) + inner(n);
}
int kept(int n)
{
    n += kept_number;
    return n;
}
int main(void)
{
    printf("%d\n", kept(2));
    return 0;
}
