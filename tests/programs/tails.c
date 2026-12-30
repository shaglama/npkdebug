// Functions whose last call is a jump: to another one, to a stub, and to a stub whose function is chosen by a resolver.
#include <stdio.h>
#include <string.h>
#include <unistd.h>
volatile int sink;
__attribute__((noinline)) int other(int n) { sink = n; return n + 1; }
__attribute__((noinline)) int says(const char *s) { sink = 1; return puts(s); }
__attribute__((noinline)) int goes(int n) { sink = 2; return other(n); }
__attribute__((noinline)) size_t long_(const char *s) { sink = 3; return strlen(s); }
int main(int argc, char **argv)
{
    int n = says("one");
    n += says("two");
    n += goes(n);
    n += (int)long_(argv[0]);
    n += getpid() > 0;
    sink = n;
    return 0;
}
