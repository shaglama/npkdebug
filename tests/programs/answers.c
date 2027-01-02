// What a recording is asked about (plan doc 04 §4): values that change in every way there is, and calls with all kinds of ends.
#include <setjmp.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

int count;
char name[8];
struct { int low, high; } range = {1, 2};
int *there;
static jmp_buf out;

__attribute__((noinline)) void adds(int n)
{
    count += n;
}
int deep(int n)
{
    int sum = n;
    if (n > 0)
        sum += deep(n - 1);
    return sum;
}
void leaves(int n)
{
    if (n == 2)
        longjmp(out, n);
    count++;
}
int main(void)
{
    int ends[2], sum;
    if (pipe(ends) != 0)
        return 1;
    adds(3);
    adds(4);
    adds(0);
    sum = deep(3);
    there = &range.high;
    *there = sum;
    memcpy(name, "by hand", 8);
    if (write(ends[1], "kernel", 7) != 7 || read(ends[0], name, 7) != 7)
        return 2;
    if (setjmp(out) == 0) {
        leaves(1);
        leaves(2);
        count = 0;
    }
    there = 0;
    adds(5);
    return count != 13;
}
