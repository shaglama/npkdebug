#include <stdio.h>
#include "parts.h"

int common = 5;
static int counter = 100;

static int helper(int n)
{
    counter += n;
    return counter;
}

int main(void)
{
    struct shared s = {3, "three"};
    int sum = helper(1) + one(&s) + two(4) + in_a_header(common);
    printf("sum %d\n", sum);
    return 0;
}
