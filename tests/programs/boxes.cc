// Types inside of types, for `set print type nested-type-limit`.
#include <cstdio>
class Machine {
public:
    enum State { Off, On };
    enum class Mode : unsigned char { Slow = 1, Fast };
    struct Wheel {
        struct Spoke {
            int length;
            union Load {
                int whole;
                float part;
            } load;
        };
        Spoke spokes[2];
        int count() const { return 2; }
    };
    typedef Wheel Round;
    union Either {
        int i;
        char c;
    };
    Wheel wheel;
    Round *other = nullptr;
    Either either = {5};
    State state = On;
    Mode mode = Mode::Fast;
    int turn(int by) { return wheel.spokes[0].length += by; }

private:
    class Secret {
        int hidden = 3;

    public:
        int tell() { return hidden; }
    };
    Secret secret;

public:
    int ask() { return secret.tell(); }
};
struct Plain {
    struct Inner {
        int a;
    } inner;
    struct {
        int b;
    } nameless;
    struct Unseen;
    Unseen *unseen;
};
template <typename T> struct Holder {
    struct Item {
        T value;
        struct Mark {
            bool set;
        } mark;
    };
    using Element = T;
    Item item;
};
namespace shop {
struct Shelf {
    struct Place {
        int row, column;
    };
    Place first;
};
}
struct Padded {
    union Of {
        long n;
        struct Two {
            short a, b;
        } two;
    } of;
    enum class Kind { A, B } kind;
    char last;
};
struct OnlyTypes {
    struct Leaf {
        int n;
    };
    static Leaf leaf;
};
OnlyTypes::Leaf OnlyTypes::leaf = {9};
int main()
{
    Machine machine;
    machine.wheel = {{{1, {2}}, {3, {4}}}};
    Plain plain = {{1}, {2}, nullptr};
    Holder<int> number = {{7, {true}}};
    Holder<const char *> text = {{"x", {false}}};
    shop::Shelf shelf = {{1, 2}};
    OnlyTypes only;
    Padded padded = {{1}, Padded::Kind::B, 'x'};
    printf("%d %d %d %s %d %d %c\n", machine.turn(1) + machine.wheel.count(), machine.ask(), plain.inner.a + plain.nameless.b, text.item.value, number.item.value + shelf.first.row, only.leaf.n, padded.last);
    return 0;
}
