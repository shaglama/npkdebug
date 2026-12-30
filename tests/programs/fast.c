// Compiled with -O2: values that are gone, functions without a call, calls that are jumps.
volatile int sink;
__attribute__((noinline)) int last(int z) { sink = z; return z * 3; }
__attribute__((noinline)) int jumps(int y) { sink = y; return last(y + 1); }
static int folded(int w) { int twice = w * 2; sink = twice; return twice; }
__attribute__((noinline)) int gone(int used, int unused)
{
    int early = used + 1;
    sink = early;
    sink = folded(used);
    return 4;
}
int main(void) { int r = jumps(5); return r + gone(2, 3); }
