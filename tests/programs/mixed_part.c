/* The part of mixed.cc that's in C. */
struct plain {
    int a;
};
typedef struct plain plain_t;
typedef struct {
    int z;
} unnamed_t;
enum tint { WARM, COLD };
union both {
    int i;
    float f;
};
typedef int number;
struct plain p;
plain_t q;
unnamed_t u;
enum tint t;
union both b;
number n;
struct plain *give(struct plain *x, enum tint c) { return x; }
static struct plain hidden(plain_t x) { return x; }
int use(void) { return hidden(p).a; }
