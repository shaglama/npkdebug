// The library of lending.c, three times. The others call `lent` by another name.
static __thread long ahead = 77;
__thread int lent = 5;
static __thread struct { int a; char b[8]; } pair = {3, "abc"};
static __thread long from_zero;
int lend(int n)
{
    lent += n;
    pair.a++;
    ahead--;
    from_zero += 2;
    return lent;
}
