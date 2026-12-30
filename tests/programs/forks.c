// A child that ends by itself, and one that becomes another program.
#include <stdio.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>
static int in_child(void) { return 5; }
static int in_parent(int status) { return WEXITSTATUS(status); }
int main(int argc, char **argv)
{
    int status = 0;
    if (argc > 1 && !strcmp(argv[1], "again"))
        return 6;
    pid_t child = fork();
    if (child == 0)
        _exit(in_child());
    waitpid(child, &status, 0);
    int first = in_parent(status);
    if (argc > 1 && !strcmp(argv[1], "exec"))
        execl(argv[0], argv[0], "again", (char *)0);
    return first;
}
