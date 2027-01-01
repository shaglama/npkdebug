#include <stdio.h>
#include "x.h" // why
#define TWICE(x) ((x) * 2)
#define LONG_ONE 1 + \
   2 /* c */ + 3
# ifdef FOO
#error something "bad" here
#endif
#if defined(BAR) && 1
#pragma pack(1)
#endif
/* a comment
   int over if two lines */
int x = 5, y = 0x1fUL, z = 017, w = 1.5e-3f, v = .5, u = 5.;
char c = 'a', d = '\n', e = '\x41', *s = "text \"with\" %d\n and int", *t = "a" "b";
unsigned long long f(int a, char **b) { return a ? b[0][1] : ~a; }
struct point { int x, y; } p = {1, 2};
enum color { RED, GREEN = 3 };
typedef struct point point_t;
union u_ { float g; double h; };
static inline const volatile int *g(void);
extern int h(int), k (int);
void loop(void) { for (int i = 0; i < 10; i++) { if (i == 3 && !x || y) continue; else break; } }
int sw(int n) { switch (n) { case 1: goto out; default: do { n--; } while (n > 0); } out: return sizeof(int) + sizeof n; }
size_t q; uint8_t r; int32_t r2; FILE *file; bool b; _Bool b2; wchar_t wc; ssize_t ss; pid_t pid; time_t tt;
register int reg; auto au; restrict re; inline in; signed si; short sh; long lo; float fl; double dou;
int arr[3] = {1,2,3}; int m = x % y ^ z & w | v << 2 >> 1; m += 1; m <<= 2; m = m <= 3; m = m >= 3; m = m != 3; p.x = 1; pp->x = 2;
_Atomic int at; _Static_assert(1, "x"); _Generic(x, int: 1); alignas(8) int al; NULL; true; false; nullptr; typeof(x) tx; __attribute__((noinline)) int ni; asm("nop"); __asm__ volatile ("nop" : : "r"(1));
label: x = 1;
int main(int argc, char *argv[]) { printf("%s\n", argv[0]); return 0; } // http://x.y/z user@host.com
/** doc comment @param x TODO: fix FIXME */
int a_b = CONSTANT + Foo_Bar(1) + foo.bar(2) + foo->baz (3) + int(4);
0x1f 0x1fUL 10L 10u 1e5 1.5 1.5f 1. .5 1.5e-3 1e+5 0b11 017 0 00x 12ab a12 _12 12_ 0xg 0X1F 1..2 -5 +5 1.e3 0x1p4 10ll 10LL 10ULL 5f 5F 1.5L 1.5l
1.5e3 1.5E-3f 3.14159 1e5f 1E5 100000 1.0f 0xdeadBEEF 0xDEADu 077L 1l 1u 1U 1i 1.0i
a@b a$b `x` #x ##y x##y a\b "a\"b" "a\\" "a\x41b" "a%db%5.2f%s%%" "\101" "\0" "\u1234" "\'" '\'' '"' "'" L"x" u8"y" R"(raw)" R"x(raw)x" 'ab' '' ""
"a" /* c */ "b" // d
/* a /* b */ c */ int
/* one */ int /* two */
// c \
int more
/* http://a.b */ /** @param x */ /** \param y */ /*! @b z */ /// @brief w
// TODO: x FIXME y XXX z todo NOTE HACK BUG
/* TODO x */
/** TODO x <b>bold</b> &amp; {@link x} @see http://x */
//! int x @return
foo() foo () foo	() foo( if( if (x) while(1) sizeof(x) return(1) int(5) a::b() a.b() A<int>(3) ~foo() !foo() (foo)() foo[3]() x = (int)foo(1) foo{} operator+(1) operator()(1)
class X { }; class X; struct Y; struct Y {int a;}; enum E; enum class F : int { a }; union U; class A::B {}; template <class T> struct Z<T*> {}; namespace n { } using namespace std; class __attribute__((x)) Q {};
class  Two ; struct
Next { };
struct { int a; } b; struct /* c */ X y; const struct X *z; struct X f(struct Y y); typename T::x y; enum { A };
x<<=1 x>>=2 a->b a.*b a->*b a::b a?b:c a&&b a||b ~a !a a^b a|b a&b a%b a*b a/b a+b a-b a<b a>b a=b a==b (a) [a] {a} a,b a;b @ $ ` \ # a:::b ... <::> <% %>
#include <a/b.h>
#include "a.h" int x /* c */
#include MACRO(1)
#  include <x>
 #include <y>
#define X
#define X 1
#define X(a,b) a##b #a "s" 'c' 12 int if /* c */ // d
#define X \
 foo(1) + int
#undef X int
#ifdef X int
#ifndef X // c
#if X > 1 && defined Y || defined(Z) int "s"
#elif 1
#else int
#endif /* X int */
#endif // X
#line 5 "x.c"
#pragma once int
#pragma omp parallel for private(x)
#warning "hi" there int
#error its bad
#import <x>
#assert x(y)
# 5 "x.c"
#
 # define Y 1
x #define Z 1
#define F(x) if (x) { return 1; }
int éa = "é" 'é' é( é1 1é;
	int	tabbed;
foo int x;
  foo int x;
foo const x
foo return x
foo bar int
foo bar baz int
foo *int
foo  int
static foo int x
; foo int x
{ foo int x
( foo int x
foo int
foo int(
foo int (x)
foo_t int x, int y
foo3 int x
foo x; foo int
foo x, foo int y;
foo<int> int x
foo::bar int x
int foo int x
foo struct bar
foo struct bar baz
foo if (x)
foo if(x)
else foo int
inline int f(int x)
extern foo char *x
foo char *ZEXPORT bar(int)
foo 5 int
foo "x" int
foo /* c */ int
/* c */ foo int
#define foo int
#define X foo int
#pragma omp for
#pragma omp parallel for int
#pragma foo bar int
# foo int
foo bar(int) int
foo bar baz(int)
foo bar *baz(int)
foo int bar(int)
foo int *bar(int)
foo unsigned int bar(int)
foo const char *bar(int)
foo  	 int x
_foo int x
foo inline int x
foo; int x
foo- int x
foo - int x
foo* int x
foo & int x
foo int; foo int;
foo, int; bar char
return foo int x
case foo int
return int x
foo int x ;
foo int x=
foo int x =
foo int x,
foo int x ,
foo int x(
foo int x (
foo int x)
foo int x )
foo int x[
foo int x [
foo int x]
foo int x ]
foo int x{
foo int x {
foo int x}
foo int x }
foo int x*
foo int x *
foo int x&
foo int x &
foo int x:
foo int x :
foo int x.
foo int x .
foo int x<
foo int x <
foo int x>
foo int x >
foo int x+
foo int x +
foo int x-
foo int x -
foo int x/
foo int x /
foo int x%
foo int x %
foo int x|
foo int x |
foo int x!
foo int x !
foo int x?
foo int x ?
foo int x~
foo int x ~
foo int x^
foo int x ^
foo int x#
foo int x #
foo int x@
foo int x @
foo int x0
foo int x 0
foo int x'c'
foo int x 'c'
foo int x\
foo int x \
foo int x//
foo int x //
foo int x->
foo int x ->
foo int x::
foo int x ::
foo int x&&
foo int x &&
foo int x**
foo int x **
foo bar int x;
foo int bar x;
foo int char x;
foo int x y;
foo int bar baz(int)
foo bar baz int x;
foo int  	 x ;
foo int x		(
foo5 int x;
foo int x5;
foo int 5;
5 int x;
foo int x; int y;
foo int x, int y;
foo int x, char int y;
foo int x = int
foo *int x;
foo int *x;
x = foo int y;
(foo int x)
(foo int x, bar char y)
f(foo int x, bar char y)
*foo int x;
a.foo int x;
a->foo int x;
a::foo int x;
#define foo int x;
#define A foo int x;
typedef foo int x;
struct foo int x;
/* */ foo int x;
"a" foo int x;
foo int if;
foo int if (
foo if int;
foo if int (
foo return int;
foo else int;
else foo int;
foo int int;
foo int x;foo int y;
{foo int x;}
foo::int x;
foo<int> int x;
foo<a> int x;
foo[1] int x;
	foo int x;
foo	int	x;
foo int foo_bar;
foo int é;
foo struct a;
foo struct a b;
foo struct a (
foo enum a, b
foo class a;
foo int\
a foo int x;
a b foo int x;
unsigned foo int x;
static foo int x;
inline foo int x;
inline static int x;
inline static int f(
foo static int x;
foo void f (
__extension__ typedef int x;
__extension__ typedef struct {
__extension__ union a;
public:
  public:
foo:
  foo:
	foo:
foo :
foo: 
foo:	
foo: // c
foo: /* c */
foo:;
foo: x = 1;
x foo:
x; foo:
{ foo:
case foo:
case 1:
default:
  default:
default :
foo1_x:
_foo:
1foo:
foo::
a ? b :
a ? b:
foo::bar:
goto foo:
int:
if:
*foo:
(foo:
foo:bar
foo:(
int a;  b;

 x  "" 
