int ext(int); void nothing(void);
int with_list(int n)
{
    int k = ext(n);
    int m = k * n;
    k = ext(m);
    return k + m;
}
void without(void)
{
    nothing();
    nothing();
}
