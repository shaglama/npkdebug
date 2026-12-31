// References to things that change after the function has begun: the caller's code says what they were.
struct Two {
    long a, b;
};
volatile int sink;
__attribute__((noinline)) void seen(int n) {
    sink = n;
    asm("");
}
__attribute__((noinline)) int plain(int &x, const long &y, Two &t) {
    seen(x);
    x = x + 1;
    seen((int)y);
    t.a = 9;
    seen(3);
    return x;
}
__attribute__((noinline)) int moved(int *p, int &&r) {
    seen(*p);
    r = 7;
    seen(r);
    return r;
}
int main(int argc, char **) {
    int n = 5;
    long m = argc + 7;
    Two t{1, 2};
    int s = plain(n, m, t);
    s += moved(&n, 4);
    return s + n + (int)t.a - 27;
}
