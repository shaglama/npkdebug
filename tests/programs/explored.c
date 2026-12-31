// Values that `explore` goes into: structures and unions inside of others, pointers to pointers, and types with other names.
typedef int whole;
enum e { X, Y };
struct none {};
typedef struct {
    int a, b;
} pair;
typedef whole *wp;
typedef void fn(int);
struct all {
    whole w;
    enum e e;
    struct none n;
    pair p;
    pair ps[2];
    wp q;
    fn *f;
    pair *pp;
    whole **qq;
    union {
        int i;
        float f;
    } u;
    void *v;
    char name[4];
    _Bool b;
};
static void stop(void) {}
int main(void) {
    whole k = 6;
    wp kp = &k;
    struct all a = {1, Y, {}, {1, 2}, {{3, 4}, {5, 6}}, kp, 0, 0, &kp, {1}, &k, "abc", 1};
    a.pp = a.ps;
    struct all *ap = &a;
    enum e x = Y;
    void *v = &k;
    struct none z;
    union {
        int i;
        float f;
    } u = {3};
    pair p = {8, 9};
    stop();
    return a.w + x;
}
