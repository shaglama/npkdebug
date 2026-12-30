// Signals: one that's handled, one that's ignored, one that kills.
#include <signal.h>
#include <stdlib.h>
#include <unistd.h>
volatile int seen;
struct item { int size; struct item *next; };
void handler(int n) { seen = n; }
static int follow(struct item *i) { return i->next->size; }
static void send(int n) { kill(getpid(), n); }
int main(int argc, char **argv)
{
    struct item last = {4, 0};
    signal(SIGUSR1, handler);
    signal(SIGUSR2, SIG_IGN);
    send(SIGUSR1);
    send(SIGUSR2);
    if (argc > 1 && argv[1][0] == 'a')
        abort();
    if (argc > 1)
        return follow(&last);
    return seen;
}
