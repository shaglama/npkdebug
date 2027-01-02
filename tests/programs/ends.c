// A program that ends in the way that its first argument asks for, for reports.
#include <setjmp.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <unistd.h>
static sigjmp_buf again;
static void handle(int signal) { siglongjmp(again, signal); }
static int look_at(const int *p) { return *p; }
int main(int argc, char **argv)
{
    const char *how = argc > 1 ? argv[1] : "exit";
    for (int i = 1; i < argc; i++)
        printf("argument %d is %s\n", i, argv[i]);
    fflush(stdout);
    if (!strcmp(how, "handled") || !strcmp(how, "both")) {
        struct sigaction a = {.sa_handler = handle};
        sigaction(SIGSEGV, &a, NULL);
        for (volatile int i = 0; i < 2; i++)
            if (!sigsetjmp(again, 1))
                look_at(NULL);
        signal(SIGSEGV, SIG_DFL);
    }
    if (!strcmp(how, "both"))
        look_at((const int *)16);
    if (!strcmp(how, "ignored")) {
        signal(SIGTERM, SIG_IGN);
        raise(SIGTERM);
    }
    if (!strcmp(how, "killed"))
        raise(SIGKILL);
    if (!strcmp(how, "waits")) {
        prctl(PR_SET_PTRACER, PR_SET_PTRACER_ANY, 0, 0, 0);          // somebody who isn't its parent may trace it
        puts("ready");
        fflush(stdout);
        for (;;)
            pause();
    }
    return 3;
}
