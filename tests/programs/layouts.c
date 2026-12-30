// Structures with holes, with bits, in each other, packed, empty and huge.
union u1 { char c; long l; } a;
union u2 { long l; char c; } b;
union u3 { char c; struct {int x, y;} s; } c;
union u4 { struct {int x, y;} s; char c; } d;
union u5 { struct {char x; int y;} s; struct {short z;} t; } e;
union u6 { char c[3]; int i; } f;
struct s1 { char c; union { char d; long l; } u; char e; } g;
struct s2 { int a:3; int :5; int b:4; char c; int d:9; long :0; short e; } h;
struct s3 { char c; struct { char x; long y; } s; short t; } i;
struct s4 { union {int q; char w;} u; char z; } j;
struct s5 { int a:3; int b:30; char c; } k;
struct __attribute__((packed)) s6 { char a; long b; short c:3; int d; } l;
struct s7 { } m;
struct s8 { char a[0]; } n;
union u7 { int x:3; unsigned y:9; char c; } o;
typedef struct s3 s3t; s3t p; struct s3 q[2], *r;
struct s9 { char big[70000]; int x; } s;
int main(void) { return 0; }
