// A program that lends its memory to a child, which becomes another program or ends at once.
#include <stdio.h>
#include <sys/wait.h>
#include <unistd.h>
volatile int lent = 1;
static int second(int n) { return n + 6; }
static int borrow(char *program)
{
    int child = vfork();
    if (child == 0) {
        lent = 2;
        if (program)
            execl(program, program, "again", (char *)0);
        _exit(3);
    }
    int status = 0;
    waitpid(child, &status, 0);
    return WEXITSTATUS(status);
}
int main(int argc, char **argv)
{
    if (argc > 1)
        return second(argc);
    int quick = borrow(0);
    int long_way = borrow(argv[0]);
    printf("%d %d %d\n", quick, long_way, lent);
    return 0;
}
