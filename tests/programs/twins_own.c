// The function that the program and its library both have, and in the library who calls it (see twins.c).
volatile int sink;
__attribute__((visibility("hidden"), noinline)) int own(int n)
{
    sink = n;
    return n * 2 + sink;
}
