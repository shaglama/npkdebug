/* Functions with results of each size, for `return`: what's left of the registers stays as it was. */
struct three { char c[3]; };
struct five { char c[5]; };
struct twelve { long a; int b; };
struct reals { float a, b; };
char letter(void) { return 1; }
short small(void) { return 1; }
int whole(void) { return 1; }
unsigned positive(void) { return 1; }
_Bool yes(void) { return 1; }
long wide(void) { return 1; }
float real(void) { return 1.5f; }
struct three three(void) { return (struct three){{1, 2, 3}}; }
struct five five(void) { return (struct five){{1, 2, 3, 4, 5}}; }
struct twelve twelve(void) { return (struct twelve){1, 2}; }
struct reals reals(void) { return (struct reals){1, 2}; }
struct three some3 = {{7, 8, 9}};
struct five some5 = {{5, 6, 7, 8, 9}};
struct twelve some12 = {77, 88};
struct reals some_reals = {2.5, 3.5};
int main(void)
{
    int n = letter() + small() + whole() + positive() + yes() + wide() + (int)real();
    return n + three().c[0] + five().c[1] + twelve().b + (int)reals().a;
}
