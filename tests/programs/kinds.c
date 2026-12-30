/* Types of C in all their forms, for tests/commands.py: what they're called, and what they're made of. */
#include <complex.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <uchar.h>
#include <wchar.h>

char a_char = 'c'; signed char a_schar = -1; unsigned char a_uchar = 255;
short a_short = -2; unsigned short a_ushort = 65535; int an_int = -3; unsigned an_uint = 3000000000u;
long a_long = -4; unsigned long a_ulong = ~0ul; long long a_llong = -5; unsigned long long a_ullong = 5;
__int128 a_big = -6; unsigned __int128 a_ubig = 7; _Bool a_bool = 1;
float a_float = 1.1f; double a_double = -2.2; long double a_ldouble = 3.3L; __float128 a_quad = 4.4Q; _Float16 a_half = 5.5f16;
float _Complex a_cfloat = 1.0f + 2.0fi; double complex a_cdouble = 3.0 - 4.0i;
int8_t an_i8 = 65; uint8_t an_u8 = 66; int64_t an_i64 = 67; size_t a_size = 68; ptrdiff_t a_diff = -69;
wchar_t a_wide = L'w'; char16_t a_c16 = u'x'; char32_t a_c32 = U'y'; char8_t a_c8 = u8'z';
wchar_t wide_text[] = L"wide\u00e9"; char16_t text16[] = u"six\u20ac"; char32_t text32[] = U"thirty\U0001F600"; const wchar_t *wide_pointer = L"behind";

const int a_const = 8; volatile int a_volatile = 9; const volatile int both = 10; int *const const_pointer = &an_int; const int *to_const = &a_const;
const char *const texts[] = {"a", "bc", NULL}; int *restrict restricted = &an_int; _Atomic int an_atomic = 11; int **to_pointer;
void *to_nothing; int (*to_array)[4]; int *array_of_pointers[3]; int cube[2][3][4]; char lines[2][5] = {"ab", "cd"}; int none[0];

int (*to_function)(int, char); void (*no_words)(); int (*many_words)(const char *, ...); int *(*gives_pointer)(void); int (*(*gives_function)(int))(char);
int (*functions[2])(void); void (*takes_function)(int (*)(int), int[]);

typedef struct { int a, b; } nameless; typedef struct tagged { struct tagged *next; nameless inner; } tagged_t; typedef int number_t; typedef number_t number_again;
typedef int row_t[4]; typedef void handler_t(int); typedef enum { ONE = 1, TWO, TEN = 10, ELEVEN } counted; typedef const char *text_t;
nameless a_nameless = {1, 2}; tagged_t a_tagged = {0, {3, 4}}; number_again a_number = 5; row_t a_row = {1, 2, 3, 4}; handler_t *a_handler; counted a_count = TEN; text_t a_text = "text";

enum negative { MINUS = -1, NULLTH, PLUS } a_negative = MINUS; enum big { HUGE = 1ull << 40 } a_huge = HUGE; enum bits { B1 = 1, B2 = 2, B6 = 6, B8 = 8 } some_bits = 10, no_bits = 0, all_bits = 31;
enum { LOOSE = 3 } loose = LOOSE; enum single { ONLY } one_only;

struct outer {
    int first;
    struct inner { char c; long l; } in;
    struct { short x, y; } unnamed_type;
    union { int i; float f; };
    struct { char deep; };
    enum small { S1, S2 } e;
    int (*call)(struct outer *, int);
    unsigned flag : 1, : 3, wide : 12;
    long long bits : 40;
    _Bool yes : 1;
    signed int minus : 4;
    const char *name;
    int rest[];
} an_outer = {1, {'i', 2}, {3, 4}, {5}, {'d'}, S2, 0, 1, 4095, -7, 1, -8, "name"};
struct outer *to_outer = &an_outer; struct empty { } an_empty; struct unknown *to_unknown; union alone { char c[8]; double d; } an_alone = {"alone"};
struct packed { char c; int i; } __attribute__((packed)) a_packed = {'p', 1}; struct holes { char a; long b; char c; short d; char e; } some_holes = {1, 2, 3, 4, 5};
typedef float four_floats __attribute__((vector_size(16))); four_floats a_vector = {1, 2, 3, 4}; typedef int two_ints __attribute__((vector_size(8))); two_ints ints_vector = {1, -2};
struct wrapped { four_floats v; int n; } a_wrapped = {{1.5f}, 1};
double special[] = {0.0, -0.0, 1.0 / 3, 1e100, 1e-5, 123456789.0, 0.1f}; long double wide_special[] = {0.1L, 1e4000L, -1.0L / 3}; _Float16 halves[] = {0.1f16, 65504.0f16}; __float128 quads[] = {0.1Q};
unsigned char bytes[] = {0, 1, 65, 200}; signed char signed_bytes[] = {-1, 65}; bool bools[] = {true, false}; int same[12] = {7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 8};
struct point { int x, y; } points[3] = {{1, 2}, {1, 2}, {3, 4}}, many_points[12]; char no_end[4] = {'a', 'b', 'c', 'd'}; char long_text[300]; char odd[] = "a\tb\\\"\x7f\x80\0z"; char runs[] = "aaaaaaaaaaaaaaaabcccccccccccccccccd";

int sum(int n, ...) { va_list l; va_start(l, n); int s = va_arg(l, int); va_end(l); return s; }
static void nothing(void) { }
int main(void) { long_text[0] = 'x'; nothing(); return sum(1, 0) + 0 * (int)a_half; }
