// The library of spaces.c. It needs the C library, so that each list has one of those too.
#include <stdio.h>
int counted;
int count(int by)
{
    counted += by;
    printf("counted %d\n", counted);
    return counted;
}
