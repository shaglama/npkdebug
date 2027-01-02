// Objects with virtual bases, one by one and in rows, and what a function gives. Some have a table that leads nowhere.
#include <cstring>
struct Root {
    int depth = 4;
    virtual ~Root() {}
};
struct Left : virtual Root {
    int left = 2;
    int twice() { return left * 2; }
};
struct Both : Left, virtual Root {
    int both = 1;
};
// The C library has other things called E
struct E : Root {
    int own = 3;
};
struct Holder {
    Left first;
    int between = 3;
    Left second;
};
// Has the base that its member has too, and a function has its name
struct Keeper : virtual Root {
    Left inner;
    int own = 6;
};
int Keeper(int n) { return n; }
struct Large {
    long a, b, c;
    Large operator+(const Large &o) const { return {a + o.a, b, c}; }
    Large again() { return {a * 2, b, c}; }
};
struct Small {
    int only;
};
enum class Kind { one, two };
union Shared {
    int whole;
    float part;
};
Large large = {1, 5, 9};
Small small = {3};
Left pair[2], *nobody;
Holder holder;
struct Keeper keeper;
Root *kept = &keeper;
Both both[2];
long table[6] = {0, 0, 0, 1, 0, 0}, other[4] = {16, 16, 3, 4};
long broken[4] = {(long)&table[4], 1, 2, 3}, elsewhere[4] = {(long)&other[1], 7, 8, 9}, number[4] = {16, 5, 6, 7};
Large made() { return large; }
Large &same() { return large; }
Large *where() { return &large; }
Small little() { return small; }
Left bare() { return Left(); }
long apart(const Small &a, const Large &b) { return (long)&b - (long)&a; }

int main() {
    E things[2], many[2][2];
    E(&row)[2] = things, (&rows)[2][2] = many;
    Root *root = &things[1];
    int numbers[3] = {1, 2, 3}, n = 5, *to = &n;
    int(&all)[3] = numbers, &one = n, *&by = to;
    Kind kinds[2] = {Kind::one, Kind::two}, (&both_kinds)[2] = kinds, &kind = kinds[1];
    Shared shared[2] = {{1}, {2}}, (&both_shared)[2] = shared, &first = shared[0];
    char word[6] = "hello", (&letters)[6] = word;
    Left *left = &both[0], *bad = (Left *)broken;
    return made().a + same().b + little().only + (large + large).a + large.again().a + where()->c + bare().left + left->twice() + row[0].own + rows[1][1].own + root->depth + all[0] + one + *by +
           (int)both_kinds[0] + (int)kind + both_shared[1].whole + first.whole + letters[0] + (bad == nobody) + (apart(small, large) != 0) + holder.between + pair[1].left + Keeper(3) + kept->depth - 170;
}
