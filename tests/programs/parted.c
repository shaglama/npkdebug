// Two source files whose debug information is kept in all the ways there are: split off, packed, and shared with another program.
struct pair { int a, b; };
int in_two(struct pair *p);
static int twice(int n)
{
    int more = n * 2;
    if (n > 100)
        goto large;
    more++;
large:
    return more;
}
int main(void)
{
    struct pair p = {1, 2};
    for (int i = 0; i < 3; i++)
        p.a += twice(i);
    return in_two(&p);
}
