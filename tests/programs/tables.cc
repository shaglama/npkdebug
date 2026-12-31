// Tables of virtual functions: pure ones, several bases, virtual bases, templates, and pointers that lead nowhere.
struct Plain {
    int a = 1;
};
struct Pure {
    virtual int must() = 0;
    virtual int may(int x) { return x; }
    virtual ~Pure() {}
};
struct Real : Pure {
    int must() override { return 5; }
    virtual void extra() {}
};
struct Same : Real {
    int more = 1;
};
struct Other {
    virtual long far(long, char) { return 1; }
    int o = 2;
};
struct Mixed : Same, Other {
    virtual void last() {}
    long far(long, char) override { return 2; }
};
struct Virt : virtual Other {
    int v = 3;
};
struct Deep : Virt, Mixed {
    int d = 4;
};
template <typename T> struct Of {
    virtual T get() { return T(); }
    T held = T();
};
struct Holder {
    Pure *p;
    Other &o;
    Of<int> of;
};
static int stop(int n) { return n; }
int main() {
    Plain plain;
    Real real;
    Same same;
    Other other;
    Mixed mixed;
    Virt virt;
    Deep deep;
    Of<int> of;
    Of<Plain> ofp;
    Holder holder = {&mixed, mixed, of};
    Pure *pure = &same;
    Other *part = &mixed;
    Pure *none = nullptr;
    Pure *wild = (Pure *)16;
    Pure *bad = (Pure *)&plain;
    void *any = &mixed;
    Pure *many[2] = {&real, &mixed};
    Pure &ref = mixed;
    Same byvalue = mixed;
    return stop(plain.a + real.must() + pure->may(2) + part->o + (none == nullptr) + (wild != nullptr) + deep.d + of.get() + ofp.get().a + virt.v +
                many[0]->may(1) + ref.may(1) + byvalue.more + holder.p->may(1));
}
