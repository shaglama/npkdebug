// The other half: a type that both know, and one of its own.
struct pair { int a, b; };
enum kind { ONE, TWO } kind = TWO;
static const char *const names[] = {"one", "two"};
int in_two(struct pair *p)
{
    int sum = p->a + p->b;
    const char *name = names[kind];
    return sum + kind + name[0];
}
