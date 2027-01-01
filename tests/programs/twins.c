// A program and its library each have a function `own` that nobody else sees (built with twins_own.c, once for each).
int own(int n);
int from_library(int n);
volatile int given = 3;
int main(void)
{
    int a = own(3);
    return from_library(given + 1) - a;
}
