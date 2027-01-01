// Ways back: several statements in a line, functions on one line, and calls between them (plan doc 04 §3).
int total;
static void add(int x)
{
    total += x;
}
static void twice(int x) { add(x); total++; add(x + 1); total++; }
static int both(int x) { return x > 2 ? both(x - 1) + 1 : x; }
static int sum(int x) { total = x; total += 2; total = 7 - total; return total * 2; }
static void none(void) { }
static void calls(void)
{
    total = 1;
    add(1); add(2); total++; add(3);
    twice(4);
    total = 3; twice(1); total = both(4); twice(2); total = 5;
    for (int i = 0; i < 2; i++) { add(i); twice(i); }
}
static void statements(void)
{
    total = 1; total += 2; total = 7 - total; total *= 2;
    total++;
    sum(3); none(); sum(4);
    none(); total = 1; total += 2; none(); total = 7 - total;
    total = sum(1) + sum(2); total++; total--;
    total = total > 3 ? sum(1) : sum(2); total = 3;
}
int main(void)
{
    calls();
    statements();
    return total & 1;
}
