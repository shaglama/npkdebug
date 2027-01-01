// Values that can't be read, and classes with and without functions.
struct Big {
    int n[4];
};
struct Counted {
    int count;
    int next() { return count + 1; }
};
struct Derived : Counted {
    int more;
};
struct Virtual {
    virtual ~Virtual() {}
    int inside = 4;
};
int look(int n, Big &gone)
{
    Big &bad = *(Big *)16;
    int &one = *(int *)8;
    char *text = (char *)3;
    int v[n];
    Counted counted = {5};
    Derived derived{};
    Virtual with_table;
    v[0] = counted.next();
    return v[0] + n;
}
int main()
{
    return look(3, *(Big *)16);
}
