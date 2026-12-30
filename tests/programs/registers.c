// The unit for floating point with every kind of number in it, and structures without a name in each other.
#include <string.h>
struct outer { int x; union { int a; struct { int b; struct { int c; struct { int z; } d; } e; } f; struct named { int n; struct { int q; } r; } g; } u; struct named n2; struct { struct { int j; } k; }; } deep;
typedef struct { struct { struct { int i; } h; } g; } unnamed_t;
unnamed_t none, *to_none;
typedef const int steady_t;
typedef volatile struct named quick_t;
volatile steady_t both_ways = 3;
steady_t *const to_steady = 0;
const quick_t quick;
quick_t quicks[2];
static unsigned char x[24][16];
static void put(int i, unsigned e, unsigned long f) { memcpy(x[i], &f, 8); x[i][8] = e; x[i][9] = e >> 8; }
#define PUSH(n) __asm__ volatile("fldt %0" ::"m"(x[n]))
#define STOP __asm__ volatile("int3")
int main(void)
{
    put(0, 0x7fff, 0x8000000000000001); put(1, 0x7fff, 0xa000000000000000); put(2, 0x7fff, 0xc000000000000000); put(3, 0xffff, 0xe000000000000000);
    put(4, 0, 1); put(5, 0x7fff, 0); put(6, 0x7fff, 0x4000000000000000); put(7, 0x4000, 0x4000000000000000);
    put(8, 0x8000, 0); put(9, 0xffff, 0x8000000000000000); put(10, 0, 0x8000000000000000); put(11, 0x7ffe, 0xffffffffffffffff);
    put(12, 1, 0x8000000000000000); put(13, 0x403e, 0x8000000000000000); put(14, 0xc03f, 0x8000000000000000); put(15, 0x3ff0, 0xd1b71758e219652c);
    put(16, 0x3ffd, 0xaaaaaaaaaaaaaaab); put(17, 0xffff, 0xc000000000000000); put(18, 0, 0);
    PUSH(16); PUSH(17); PUSH(18); __asm__ volatile("fld1; fchs; fldpi");
    STOP;
    __asm__ volatile("fstp %%st(0); fstp %%st(0)" ::);
    STOP;
    __asm__ volatile("fninit" ::); PUSH(0); PUSH(1); PUSH(2); PUSH(3); PUSH(4); PUSH(5); PUSH(6); PUSH(7);
    STOP;
    __asm__ volatile("fninit" ::); PUSH(8); PUSH(9); PUSH(10); PUSH(11); PUSH(12); PUSH(13); PUSH(14); PUSH(15);
    STOP;
    short control = 0x1b72;
    float zero = 0;
    __asm__ volatile("fninit; fld1; fldcw %0; fdivs %1; fwait" ::"m"(control), "m"(zero));
    return deep.x + none.g.h.i;
}
