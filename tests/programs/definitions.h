#ifndef DEFINITIONS_H
#define DEFINITIONS_H
#define DEEP 77
#define WRAP(x) deep_##x
#define INNER(a, b) (a + b + DEEP)
static inline int from_header(int z)
{
#define LOCAL_ONE 5
    int q = z + LOCAL_ONE;
#undef LOCAL_ONE
    return q + DEEP;
}
#define AFTER 99
#endif
