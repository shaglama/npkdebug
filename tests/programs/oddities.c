// Values and types of a kind that one seldom meets: numbers that are none, text that breaks off, and structures without an end.
typedef _Complex double Wave;
typedef int *volatile Kept;
union raw { unsigned char bytes[16]; long double value; };
union raw raws[] = {
    {{0, 0, 0, 0, 0, 0, 0, 0x80, 0, 0}},          // 0: the first bit is set though the exponent is nothing
    {{1, 0, 0, 0, 0, 0, 0, 0x80, 0, 0x80}},       // 1: the same, negative
    {{1}},                                        // 2: the smallest number
    {{1, 0, 0, 0, 0, 0, 0, 0, 1, 0}},             // 3: the first bit is missing
    {{0, 0, 0, 0, 0, 0, 0, 0x40, 0x10, 0xc0}},    // 4: the same, negative
    {{0, 0, 0, 0, 0, 0, 0, 0x80, 0xff, 0x7f}},    // 5: infinite
    {{0, 0, 0, 0, 0, 0, 0, 0xc0, 0xff, 0xff}},    // 6: no number
};
float floats[] = {-__builtin_nanf(""), __builtin_inff(), -__builtin_inff(), 1e30f, -1e30f, 1.7f, -1.7f};
_Float16 halves[] = {-__builtin_nanf16(""), __builtin_nanf16(""), __builtin_inff16(), -__builtin_inff16(), 1.7f16};
_Complex float wave = 1.5f + 2.5fi, waves[2];
Wave long_wave = 1 - 2i;
_Complex long double longest = 3 + 4i;
struct { _Complex float wave; long double number; } together;
char cut[] = "abcd \305", cut_early[] = "a\305", cut_twice[] = "ab\305\305", mended[] = "a \305x";
struct open { int count; char kind; char text[]; } opened = {3, 'o', "open end"};
struct { int count; short numbers[]; } few = {2, {5, 6}};
struct rows {
    int first;
    struct { int a; struct { char q; int r; } in; char b; } one;
    struct { int a; struct { char q; int r; } in[3]; struct { char s; } last; char b : 3; } many[2];
    union { int u; short w; } either[3];
    struct { int l; } last;
} rows;
struct plain_rows { struct { int a; char b; } rows[2]; } plain_rows;
struct __attribute__((packed)) wide { long a : 3, b : 62, c : 5; } wide = {1, -5, 7};
Kept *kept, **kept_twice;
int *volatile *const *pointers;
int main(void)
{
    return wide.a - 1;
}
