/* Compiled with -O2: `outer` begins with `inner`, which is folded in right there, and both call what they get `n`. */
volatile int sink = 7;
static inline __attribute__((always_inline)) int inner(int n)
{
    int twice = sink * 2;
    return twice + n;
}
static __attribute__((noinline)) int outer(int n)
{
    int own = n * 5;
    return inner(100) ^ own;
}
int main(void)
{
    return outer(3) + outer(8) == 0;
}
