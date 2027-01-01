// One of two files with the same name, each with functions that go by the same names as those of the other.
static int number = 1;
static int size(int n)
{
    number += n;
    return number;
}
int north(int n)
{
    return size(n) + 1;
}
