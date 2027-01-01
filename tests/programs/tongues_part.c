// The half in C.
static int class_ = 5;
struct here { int a; };
static struct here first = {4};
int spoken(void)
{
    return class_ + first.a;
}
