// Macros of all sorts, compiled so that debug information knows them: with arguments, with ## and #, undefined, defined again, and in
// headers, one of which is read twice.
#define FIRST 1
#include "definitions.h"
#define TWICE(x) ((x) * 2)
#define STR(x) #x
#define XSTR(x) STR(x)
#define CAT(a, b) a##b
#define XCAT(a, b) CAT(a, b)
#define VA(f, ...) f(__VA_ARGS__)
#define VB(args...) sum(args)
#define VC(f, rest...) f(1, ## rest)
#define VD(f, ...) f(1 __VA_OPT__(,) __VA_ARGS__)
#define EMPTY
#define NOARGS() 42
#define SELF SELF + 1
#define PING PONG
#define PONG PING
#define OBJ (value)
#define LONGER(a, b, c)  a   +   b /* a remark */ + \
   c
#define CH 'x'
#define TEXT "some text"
#define n_field n
#define TYPE struct pair
#define PAREN (
#define HAS_COMMA 1, 2
#define HAS_BRACE { 1
#define TWO_WORDS 3 4
#define QUOTE "a" "b"
#define STRINGY(x) #x " " #x
#define SPACED( a ,  b ) a    b
#define KEYWORD sizeof
#define UNUSED_ARG(x) 7
#define NEST(x) UNUSED_ARG(x) + x
#define MINUS -
#define LT <
#define LONG_ONE 123456789012345678901234567890
#define NAMED_(x) f_##x
#define NAMED(x) NAMED_(x)
#include "definitions_outer.h"
#undef FROM_OUTER
#undef TAIL
#undef THERE
#define BETWEEN 5
#include "definitions_inner.h"
int deep_one = 11, value = 5, ab = 12;
struct pair { int n, m; } p = {3, 4};
int sum(int a, int b) { return a + b; }
int main(void)
{
    int n = TWICE(FIRST), ONE = 1;
    n += from_header(DEEP);
#undef TWICE
#define TWICE(x) ((x) * 20)
    n += TWICE(2);
    return n - n + ONE + INNER(1, 2) - 80 + NOARGS() - 43 + f_outer() + f_direct() - 4;
}
#define LATE 1
