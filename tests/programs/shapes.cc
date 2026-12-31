// Classes of all shapes, for what ptype writes of them: access, bases, methods of every kind, templates, scopes, unions without a name.
struct A {
    int a;

private:
    int b;

public:
    int c;
    void f() {}

private:
    void g() {}
};
class B {
    int a;
    void f() {}
};
class C {
public:
    int a;
    void f() {}
};
struct D {
protected:
    int a;
};
struct E {
    int x;
    void f() {}

private:
    void g() {}
};
class F {
    int a;

public:
    int b;
    int c;

private:
    int d;

protected:
    void m() {}
};
struct G : A, private C {
    typedef int num;
    num n;
    using other = long;
    other o;
    static int s;
    int bit : 3;
    enum { One, Two } k;
    struct In {
        int z;
    } in;
    union {
        int u1;
        char u2;
    };
    struct {
        int w;
    };
    void (*fp)(int);
    int &r = n;
    const int *const cp = &n;
    volatile int v;
};
struct H : virtual A, protected virtual E {
    virtual void pure() = 0;
    explicit H(int) {}
    H(const H &) = default;
    ~H() = default;
    static void st(int, char) {}
    void c() const volatile {}
    void rr() && {}
    int noex(int a, ...) noexcept { return a; }
    template <int N, typename T> T t(T x) { return x + N; }
};
struct I : H {
    I() : H(1) {}
    void pure() override {}
};
template <typename T, int N, typename U> struct J {
    T t;
    U u;
    T arr[N];
    J<T, N, U> *next;
    J<U, N, T> *swapped;
    void set(T a, U *b) {
        t = a;
        u = *b;
    }
};
struct K {
    int kk;
};
template <typename T> struct L {
    T *p;
    const T &get() { return *p; }
};
namespace n {
struct Z {
    int z;
};
typedef Z Zed;
enum Q { q1, q2 };
} // namespace n
typedef n::Z Zee;
typedef struct {
    int anon;
} Named;
struct M;
M *gm;
struct Abstract {
    virtual ~Abstract() {}
    int m;
};
A a;
B b;
C c;
D d;
E e;
F f;
G *g;
I *i;
J<int, 3, char> j;
J<K, 2, n::Z> jk;
L<n::Z> l;
Zee zee;
n::Zed zed;
Named named;
Abstract ab;
n::Q q;
int G::s = 4;
bool yes = true;
wchar_t wc = L'x';
char16_t c16 = u'y';
char32_t c32 = U'z';
char8_t c8 = u8'w';
static int stop(int n) { return n; }
int main() {
    a.f();
    c.f();
    e.f();
    i = new I;
    i->pure();
    i->st(1, 'c');
    i->c();
    static_cast<I &&>(*i).rr();
    i->noex(1);
    i->t<4>(2.5);
    char ch = 'c';
    j.set(1, &ch);
    jk.set(K(), new n::Z());
    l.p = &zee;
    l.get();
    g = new G;
    return stop(0);
}
