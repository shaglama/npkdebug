#include "parts.h"

static int counter = 200;
struct only_declared { int inside; };
struct only_declared known_here = {7};

static int helper(int n)
{
    counter += n * 2;
    return counter;
}

int one(struct shared *s)
{
    s->number++;
    return helper(s->number) + in_a_header(1);
}
