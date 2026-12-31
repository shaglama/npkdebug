// Pointers to members: data, functions, virtual ones, those of a second base, and none.
struct Base {
    int base = 1;
    virtual int which() { return 1; }
    int plain() const { return 2; }
};
struct Two {
    int two = 2;
    virtual int other(int) { return 3; }
    virtual void third() {}
};
struct Both : Base, Two {
    int both = 3;
    int which() override { return 4; }
    static int stat(int a) { return a; }
    int arr[3] = {7, 8, 9};
};
static int stop(int n) { return n; }
int main() {
    int Both::*data = &Both::both;
    int Both::*nodata = nullptr;
    int (Both::*arr)[3] = &Both::arr;
    int Both::*first = &Both::base;
    int Both::*second = &Both::two;
    int (Both::*virt)() = &Both::which;
    int (Both::*con)() const = &Both::plain;
    int (Both::*oth)(int) = &Both::other;
    void (Both::*thi)() = &Both::third;
    int (Both::*none)() = nullptr;
    int (*st)(int) = &Both::stat;
    int (Base::*bv)() = &Base::which;
    Both b;
    b.*data = 5;
    return stop(b.*data + (nodata == nullptr) + (b.*arr)[0] * 0 + b.*first + b.*second + (b.*virt)() + (b.*con)() + (b.*oth)(1) + st(1) + (b.*bv)() +
                (none == nullptr) + (thi == nullptr));
}
