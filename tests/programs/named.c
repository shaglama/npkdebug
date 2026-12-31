// Numbers under other names, and constant ones: what comes out when something is worked out from them.
typedef int I;
typedef long L;
typedef unsigned U;
typedef short S;
typedef float F;
typedef double D;
typedef long double LD;
typedef __int128 T;
typedef _Bool B;
enum e { X = 1 };
typedef enum e E;
typedef unsigned char UC;
typedef unsigned long UL;
typedef long long LL;
typedef int vec __attribute__((vector_size(16)));
typedef vec V;
static void stop(void) {}
int main(void) {
    I i = 1;
    L l = 2;
    U u = 3;
    S s = 4;
    F f = 5;
    D d = 6;
    LD ld = 7;
    T t = 8;
    B b = 1;
    E e = X;
    UC c = 1;
    UL ul = 1;
    LL ll = 1;
    volatile int vi = 1;
    const long cl = 2;
    const L ccl = 3;
    V v = {1, 2, 3, 4};
    const float cf = 1;
    volatile enum e ve = X;
    const T ct = 1;
    stop();
    return i + l + u + s + f + d + ld + t + b + e + c + ul + ll + vi + cl + ccl + v[0] + cf + ve + ct;
}
