// Values of every kind of type that C has. Everything is set before show() is called.
#include <stdint.h>
enum color { RED, GREEN = 5, BLUE };
enum flags { F_READ = 1, F_WRITE = 2, F_EXEC = 4 };
struct point { int x, y; };
union number { int i; float f; };
struct bits { unsigned a : 3, b : 5; int c : 7; };
struct node { int v; struct node *next; };
typedef int (*operation)(int, int);
typedef struct point place;
struct everything {
    char name[12];
    enum color c;
    struct point p[2];
    union number u;
    struct bits b;
    struct node *head;
    operation f;
};
static int add(int a, int b) { return a + b; }
int counter = 41;
static const char *words[3] = {"one", "two", 0};
int matrix[2][3] = {{1, 2, 3}, {4, 5, 6}};
int show(void) { return counter; }
int main(void)
{
    signed char sc = -5; unsigned char uc = 200; char c = 'A', nl = '\n';
    short s = -300; unsigned short us = 60000;
    int i = -70000; unsigned u = 4000000000u;
    long l = -5000000000; unsigned long ul = 18000000000000000000u;
    _Bool yes = 1; float f = 2.5f; double d = 0.1; long double ld = 1.25L; __int128 big = 1;
    enum color blue = BLUE, odd = 3; enum flags rw = F_READ | F_WRITE;
    const char *text = "tab\t quote\" one\001 high\303\251"; const char *none = 0;
    struct node n2 = {2, 0}, n1 = {1, &n2};
    struct everything all = {"hello", GREEN, {{1, 2}, {3, 4}}, {.f = 1.5f}, {5, 17, -3}, &n1, add};
    int same[10] = {1, 1, 1, 1, 1, 1, 1, 1, 1, 2}, zeros[300] = {0};
    char padded[8] = "ab", full[3] = {'x', 'y', 'z'};
    place here = {7, 8}; void *nowhere = 0; volatile int v = 9; int *pi = &i; int **ppi = &pi;
    int n = 3; int varying[n]; for (int k = 0; k < n; k++) varying[k] = k * k;
    struct { int inner; union { int left; float right; }; } unnamed = {1, {2}};
    double inf = 1e308 * 10, nan = inf - inf, tiny = 1e-300, whole = 3.0;
    big <<= 100;
    return show() + words[0][0] + (int)(sc + uc + c + nl + s + us + i + u + l + ul + yes + f + d + ld + big + blue + odd + rw) + (none == nowhere)
        + (int)text[0] + all.c + same[0] + zeros[0] + padded[0] + full[0] + here.x + v + **ppi + varying[0] + unnamed.inner + (int)(nan + tiny + whole);
}
