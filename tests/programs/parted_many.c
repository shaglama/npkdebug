// Compiled forty times, with a number from 0 to 39: a package of split files with so many that some have the same place in its table.
#define JOINED(a, b) a##b
#define NAMED(a, b) JOINED(a, b)
#define NUMBER NAMED(1, PART)
#define TEN(t) X(t##0) X(t##1) X(t##2) X(t##3) X(t##4) X(t##5) X(t##6) X(t##7) X(t##8) X(t##9)
struct NAMED(box, PART) { int number; char room[1 + 2 * (NUMBER - 100)]; };
struct NAMED(box, PART) NAMED(own, PART) = {NUMBER - 100, {0}};
int NAMED(part, PART)(int n)
{
    int here = n + NAMED(own, PART).number;
    return here * 2;
}
#if NUMBER == 100
#define X(n) int part##n(int);
TEN(0) TEN(1) TEN(2) TEN(3)
#undef X
#define X(n) sum += part##n(1);
int main(void)
{
    int sum = 0;
    TEN(0) TEN(1) TEN(2) TEN(3)
    return sum != 1640;
}
#endif
