// C++ without its library: scopes, classes of all kinds, templates, operators, references, pointers to members.
namespace {
int hidden = 7;
struct Secret {
    int value;
};
int inside(int n) { return n + hidden; }
} // namespace
namespace shop {
enum Colour { Red, Green = 4, Blue };
enum class State : unsigned char { Open = 1, Closed };
typedef unsigned long Count;
int stock = 12;
namespace deep {
struct Shelf {
    int height;
    Colour colour;
    static const int limit = 9;
};
double rate(double by) { return by * 1.5; }
int stock = 3;
} // namespace deep
inline namespace v2 {
struct Label {
    char text[8];
};
int newest(int n) { return n - 1; }
} // namespace v2
class Item {
public:
    Item(int id, double price) : id_(id), price_(price) { made++; }
    virtual ~Item() {}
    virtual double cost(int many) const { return price_ * many; }
    int id() const { return id_; }
    static int count() { return made; }
    static int made;
    Item &operator+=(int more) {
        id_ += more;
        return *this;
    }
    bool operator==(const Item &other) const { return id_ == other.id_; }
    int operator()(int n) { return id_ * n; }
    int operator[](int n) const { return id_ + n; }
    operator int() const { return id_; }
    enum Kind { Plain, Special = 9 };
    struct Part {
        int size;
        Kind kind;
    };
    Part part = {3, Special};

protected:
    int id_;

private:
    double price_;
    friend struct Clerk;
};
int Item::made = 0;
class Gift : public Item {
    const char *card;

public:
    Gift(int id, const char *text) : Item(id, 2.5), card(text) {}
    double cost(int many) const override { return Item::cost(many) + 1; }
    const char *text() const { return card; }
};
struct Base {
    int base = 1;
    virtual int which() { return 1; }
    virtual ~Base() {}
};
struct Left : virtual Base {
    int left = 2;
    int which() override { return 2; }
};
struct Right : virtual Base {
    int right = 3;
};
struct Both : Left, protected Right {
    int both = 4;
    int which() override { return 4; }
};
struct Clerk {
    int look(const Item &i) { return i.id_; }
    template <typename T> T twice(T x) { return x + x; }
};
union Either {
    int number;
    float real;
    Either() : number(5) {}
};
} // namespace shop
template <typename T, int N = 2> struct Pair {
    T first[N];
    typedef T value;
    T sum() const {
        T all = T();
        for (int i = 0; i < N; i++)
            all += first[i];
        return all;
    }
    Pair<T, N> &self() { return *this; }
};
template <> struct Pair<char, 1> {
    char only;
};
template <typename T> T larger(T a, T b) { return a > b ? a : b; }
template <typename... A> int many(A... all) { return sizeof...(all); }
int add(int a, int b) { return a + b; }
double add(double a, double b) { return a + b; }
int add(const char *a) { return a[0]; }
int add(shop::Item &a) { return a.id(); }
static long over(long a, int b = 3) { return a * b; }
using namespace shop::deep;
namespace store = shop::deep;
using shop::Item;
struct Flags {
    unsigned a : 3;
    bool on : 1;
    int : 4;
    signed char b;
};
static int stop(int n) { return n; }
static int visit(shop::Item &item, const shop::Gift *gift, int &&moved, bool right) {
    struct Local {
        int own;
        shop::State state;
    } local = {moved, shop::State::Closed};
    int shop::Item::Part::*where = &shop::Item::Part::size;
    double (shop::Item::*how)(int) const = &shop::Item::cost;
    auto lambda = [&](int n) { return n + local.own + item.id(); };
    int total = lambda(2) + item.part.*where + (int)(gift->*how)(2);
    return stop(total) + right;
}
int main() {
    shop::Item plain(5, 1.25);
    shop::Gift gift(8, "for you");
    shop::Both both;
    shop::Base *base = &both;
    shop::Right *right = (shop::Right *)&both;
    shop::Left &left = both;
    shop::Either either;
    shop::Clerk clerk;
    shop::Label label = {"new"};
    Pair<int> ints = {{4, 6}};
    Pair<shop::Colour, 3> colours = {{shop::Red, shop::Blue, shop::Green}};
    Pair<char, 1> one = {'x'};
    Secret secret = {inside(2)};
    Shelf shelf = {180, shop::Green};
    Flags flags = {5, true, -2};
    const shop::Item &steady = gift;
    void (*nothing)() = nullptr;
    char16_t wide[] = u"wi\u00e4";
    int answer = visit(gift, &gift, 11, true) + (int)rate(4) + larger(3, 9) + (int)larger(2.5, 1.5) + many(1, 'a', 2.0);
    answer += add(1, 2) + (int)add(1.5, 2.5) + add("z") + add(plain) + (int)over(4) + clerk.look(plain) + clerk.twice(4) + (int)clerk.twice(1.5);
    answer += ints.sum() + colours.self().first[0] + one.only + base->which() + left.left + right->right + either.number + label.text[0];
    answer += shop::newest(4) + secret.value + shelf.height + flags.a + steady.id() + (nothing == nullptr) + (int)wide[0] + plain(2) + plain[3] +
              (plain == gift) + shop::Item::count() + shop::stock + (int)(gift += 2);
    return stop(answer) & 1;
}
