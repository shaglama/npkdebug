#include "parts.h"

static int counter = 300;
struct only_declared *not_known_here;

static int helper(int n)
{
    static int calls;
    calls++;
    counter += n * 3;
    return counter + calls;
}

int two(int n)
{
    common++;
    return helper(n);
}
