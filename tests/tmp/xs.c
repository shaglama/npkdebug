#include <cpuid.h>
#include <stdio.h>
int main(void)
{
    unsigned a, b, c, d;
    __get_cpuid_count(13, 0, &a, &b, &c, &d);
    printf("mask %x%08x size %u most %u\n", d, a, b, c);
    for (unsigned i = 2; i < 24; i++) {
        __get_cpuid_count(13, i, &a, &b, &c, &d);
        if (a) printf("part %u at %u size %u flags %x\n", i, b, a, c);
    }
}
