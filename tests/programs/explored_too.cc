// The same for C++: bases, references, static members, and pointers to members.
struct base {
    int b = 16;
    static int st;
};
int base::st = 3;
struct der : base {
    der(int &q) : r(q), k(q) {}
    int &r;
    const int k;
    int f() { return k; }
    bool flag = true;
    int *none = nullptr;
    int zero[0];
    int mat[2][2] = {};
};
typedef const int cint;
typedef cint cint2;
enum class col { red };
static void stop() {}
int main() {
    int q = 9;
    der d(q);
    int &rq = q;
    der &rd = d;
    const der *pd = &d;
    const cint2 c2 = 4;
    volatile int vi = 3;
    int &&rr = 5;
    col co = col::red;
    int der::*pm = &der::b;
    int (der::*pf)() = &der::f;
    bool yes = true;
    cint2 *pc = &c2;
    der dd[2] = {d, d};
    stop();
    return d.f();
}
