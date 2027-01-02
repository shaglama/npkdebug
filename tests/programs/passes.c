// A function that's called a hundred times, for conditions that are false most of the time.
static int sum;
static int twice(int n) { return 2 * n; }
static int add(int n)
{
    sum += n;
    return sum;
}
int main(void)
{
    for (int i = 1; i <= 100; i++)
        add(i);
    return sum != 5050 || twice(2) != 4;
}
