/* One value of each kind, to be cast, listed, compared and assigned (tests/questions/casts-*.txt). */
struct point { int x, y; };
struct pair { int x, y; };
struct wide { long a; char b[8]; };
struct deep { struct point at; int many[3]; char name[6]; double d; struct { int inner; } un; };
struct bits { unsigned a : 3; int b : 5; int c; };
union either { int i; float f; };
union mix { struct point p; double d; char c[8]; };
enum color { RED, GREEN = 5 };
typedef int four __attribute__((vector_size(16)));

int n = 7;
long l = -3;
char c = 'a';
double d = 2.5;
float f = 1.5f;
_Bool b = 1;
long double ld = 3.25L;
enum color e = GREEN;
__int128 big = 99;
_Complex double cd = 1.0;
int *p = &n;
char *s = "abc";
int arr[2] = {1, 2};
char text[8] = "seven";
double reals[2] = {1.5, 2.5};
int grid[2][3] = {{1, 2, 3}, {4, 5, 6}};
int *ptrs[2] = {&n, 0};
struct point pt = {3, 4};
struct pair pr = {5, 6};
struct wide w = {9, "wide"};
struct deep deep = {{1, 2}, {3, 4, 5}, "nam", 1.5, {7}};
struct bits bits = {5, -3, 9};
union either un = {1065353216};
union mix mix = {{1, 2}};
four v4 = {1, 2, 3, 4};

int fn(int x) { return x + 1; }
int main(void) { return fn(n) == 8 ? 0 : 1; }
