// Variables that the compiler has left out, but for a rule how to compute them: with floating-point numbers of every kind (WP-15).
double sink;
float some[4];
long out;
__attribute__((noinline)) void use(double d) { sink += d; }
int count(double a, float *p, int n)
{
    double half = a * 1.5 + n;
    float grown = p[1] * 2.5f;
    double less = p[2] - a;
    long whole = (long)(a * 3.25);
    double large = less * less + 1e300;
    use(a);
    out = n;
    use(a + 1);
    return n + (n > 3);
}
int main(int c, char **v) { return count(c, some, c) - 1; }
