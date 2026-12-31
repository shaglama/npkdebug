/* Compiled with -O2: `mixed` is folded in where the program is busy, and called where it seldom comes to. */
volatile int sink;
static int mixed(int n)
{
    int sum = 0;
    for (int i = 0; i < n; i++) {
        sum += i * sink;
        if (sum % 3 == sink % 5)
            sum ^= n;
        for (int k = i; k < n; k++)
            sum -= k / (i + sink % 7 + 1);
    }
    sink = sum;
    for (int i = n; i > 0; i /= 2)
        sum = sum * 3 + i % 11;
    sink = sum;
    return sum / 2;
}
__attribute__((cold, noinline)) int seldom(int n) { return mixed(n + 5) + 1; }
__attribute__((cold, noinline)) int never(int n) { return mixed(n - 5) - 1; }
__attribute__((flatten)) int main(int argc, char **argv)
{
    int all = 0;
    for (int i = 0; i < argc + 2; i++)
        all += mixed(i);
    if (argc < 10)
        all += seldom(argc);
    if (argc > 100)
        all += never(argc);
    return all > 1000;
}
