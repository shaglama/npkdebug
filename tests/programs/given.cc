// Classes that functions take and give back, with their own ways to be copied and to end, and with operators of all kinds.
struct Small {
    int a;
};
struct Kept {
    int a;
    Kept(int n) : a(n) {}
    Kept(const Kept &o) : a(o.a + 100) {}
    ~Kept() { gone++; }
    static int gone;
    int own() const { return a; }
};
int Kept::gone = 0;
struct Moved {
    int a;
    Moved(int n) : a(n) {}
    Moved(Moved &&o) : a(o.a) { o.a = -1; }
};
struct Made {
    int a = 3;
    double b = 1.5;
    Made() = default;
    ~Made() {}
};
struct Table {
    virtual int f() { return 6; }
    int x = 7;
};
struct Pair {
    long a, b;
};
struct Real {
    double x, y;
};
struct Big {
    long a[4];
};
int takes(Small s) { return s.a; }
int takes_kept(Kept k) { return k.a; }
int takes_made(Made m) { return m.a; }
int takes_table(Table t) { return t.f() + t.x; }
Kept gives(int n) { return Kept(n); }
Made makes() { return Made(); }
Table gives_table() { return Table(); }
Pair gives_pair() { return {1, 2}; }
Real gives_real() { return {1.5, 2.5}; }
Big gives_big() { return {{1, 2, 3, 4}}; }
const char *gives_text(bool yes) { return yes ? "yes" : "no"; }
int &gives_place(int n) {
    static int all[3] = {4, 5, 6};
    return all[n];
}
bool turns(bool b) { return !b; }
wchar_t next(wchar_t c) { return c + 1; }
enum class Mode : char { Off, On = 7 };
Mode other(Mode m) { return m == Mode::On ? Mode::Off : Mode::On; }
struct With {
    int n = 2;
    Kept give() { return Kept(n); }
    int add(Kept k, int m) { return k.a + m + n; }
    With &self() { return *this; }
    operator long() const { return n * 10; }
    explicit operator bool() const { return n != 0; }
    With operator-() const {
        With w;
        w.n = -n;
        return w;
    }
    With &operator++() {
        n++;
        return *this;
    }
    With operator++(int) {
        With w = *this;
        n++;
        return w;
    }
    int operator*() const { return n * 2; }
    Small *operator->() {
        static Small s{42};
        return &s;
    }
    bool operator<(int m) const { return n < m; }
    friend bool operator<(int m, const With &w) { return m < w.n; }
    friend int operator%(const With &w, const Small &s) { return w.n * 100 + s.a; }
    bool operator!() const { return n == 0; }
    With &operator=(int m) {
        n = m;
        return *this;
    }
    int operator,(int m) { return m; }
};
static int stop(int n) { return n; }
int main() {
    Small small{1};
    Kept kept(2);
    Made made;
    Table table;
    With with;
    int number = 5;
    Mode mode = Mode::On;
    Moved moved(9);
    int sum = takes(small) + takes_kept(kept) + takes_made(made) + takes_table(table) + gives(1).a + makes().a + gives_table().f() + gives_pair().a +
              (int)gives_real().x + (int)gives_big().a[1] + gives_text(true)[0] + gives_place(1) + turns(true);
    sum += (int)next(L'a') + (int)other(mode) + with.give().a + with.add(kept, 1) + with.self().n + (int)(long)with + (bool)with + (-with).n + (++with).n +
           (with++).n + *with + with->a + (with < 3) + (3 < with) + with % small + !with + moved.a + kept.own();
    with = 2;
    sum += (with, 3);
    return stop(sum) & number & 1;
}
