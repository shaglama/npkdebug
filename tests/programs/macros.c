// Compiled with -g3: macros are known.
#define SIZE 12
#define TWICE(x) ((x) * 2)
int main(void)
{
    int n = TWICE(SIZE);
#undef SIZE
#define SIZE 13
    return n - TWICE(SIZE) + 2;
}
