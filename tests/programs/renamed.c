// Functions and variables that the linker knows by another name than their author, as in the C library.
int count __asm__("counted") = 3;
static int hidden __asm__("concealed") = 4;
extern int alias_of_count __attribute__((alias("counted")));
int add(int a, int b) __asm__("sum_of");
int add(int a, int b)
{
    int both = a + b;
    return both;
}
static int twice(int n) __asm__("doubled");
__attribute__((noinline)) static int twice(int n)
{
    return add(n, n);
}
int plain(int n) { return n + 1; }
int other_name(int n) __attribute__((alias("plain")));
int weak_name(int n) __attribute__((weak, alias("doubled")));
static inline __attribute__((always_inline)) int part(int n) { int inner = n * 3; return inner; }
int part_outside(int n) __asm__("part");
int part_outside(int n) { return n + 100; }
int main(void)
{
    count++;
    hidden += twice(count);
    return part(hidden) + other_name(1) + weak_name(2) + part_outside(5) - part_outside(5) + alias_of_count > 1000;
}
