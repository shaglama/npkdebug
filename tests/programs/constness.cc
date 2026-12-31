// Methods that are there twice, for objects that are constant and for those that aren't.
#include <cstdio>
struct S {
    int v;
    int get() const { return 1; }
    int get() { return 2; }
    int &at(int) { return v; }
    const int &at(int) const { return v; }
    int only() const { return 3; }
    int two() volatile { return 4; }
    int two() const { return 5; }
    int operator[](int) const { return 10; }
    int operator[](int) { return 20; }
    int operator*() { return 30; }
    int operator*() const { return 40; }
};
struct D : S {
    int own;
};
int main() {
    S s = {7};
    const S c = {8};
    D d;
    d.v = 9;
    const D cd = d;
    S *p = &s;
    const S *q = &c;
    S &r = s;
    const S &rc = s;
    volatile S vs = {1};
    int n = s.get() + c.get() + s.at(0) + c.at(0) + s.only() + s[0] + c[0] + *s + *c + vs.two() + c.two();
    printf("%d\n", n);
    return 0;
}
