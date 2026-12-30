// A parent and a child that go their own ways after the fork, and meet only at the end.
#include <stdio.h>
#include <sys/wait.h>
#include <unistd.h>
int shared = 1;
static int child(int n)
{
    shared += n;
    shared *= 2;
    return shared;
}
static int parent(int n)
{
    shared -= n;
    shared *= 3;
    return shared;
}
int main(void)
{
    int status = 0;
    pid_t who = fork();
    if (who == 0)
        _exit(child(4));
    int own = parent(2);
    waitpid(who, &status, 0);
    printf("%d %d\n", own, WEXITSTATUS(status));
    return 0;
}
