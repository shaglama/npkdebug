// The other one of the two. Its functions stand at the same lines, as far as they can.
static int number = 2;
static int size(int n)
{
    number *= n;
    return number;
}
int north(int n);
int south(int n) { return size(n) - 1; }
int main(void)
{
    return north(3) + south(4);
}
