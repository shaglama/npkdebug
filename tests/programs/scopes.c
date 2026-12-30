// Names in blocks: some hide others, some are gone again, and some belong to a function for good.
static int level = 1;
static int shared(void) { return level; }
enum outer { FIRST = 10, SECOND };
typedef long number_t;
int nested(int level)
{
    typedef short number_t;
    enum inner { FIRST = 20, THIRD };
    struct pair { char a, b; } pair = {'a', 'b'};
    static int calls = 5;
    number_t small = 3;
    calls++;
    {
        int level = 100, calls = 200;
        long only_here = level + calls;
        for (int i = 0; i < 2; i++) {
            char level = 'x';
            only_here += level + i;
        }
        small += only_here;
    }
    {
        double level = 2.5;
        small += level + THIRD;
    }
    return small + pair.a + level;
}
int main(void)
{
    number_t big = SECOND;
    int row[2][2] = {{1, 2}, {3, 4}};
    const int fixed_row[3] = {5, 6, 7};
    register int fast = 9;
    big += nested(2) + shared() + row[1][0] + fixed_row[0] + fast;
    return big > 1000;
}
