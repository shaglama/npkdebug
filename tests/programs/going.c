// A program that goes on until somebody says so, for who talks to the debugger meanwhile.
#include <unistd.h>
volatile int count, enough;
static void tick(void) { count++; }
static void late(void) { enough = 2; }
int main(void)
{
    alarm(120);
    while (!enough) {
        tick();
        usleep(2000);
    }
    late();
    return enough;
}
