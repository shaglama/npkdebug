// A program at a terminal: it asks for a name, changes how the terminal is set, or waits for Ctrl-C.
#include <signal.h>
#include <stdio.h>
#include <string.h>
#include <termios.h>
#include <unistd.h>
static volatile int signals;
static void count(int n) { signals++; }
static void stop(void) {}
static void ask(void)
{
    char name[40] = "";
    printf("name?");
    fflush(stdout);
    if (fgets(name, sizeof name, stdin))
        name[strcspn(name, "\n")] = 0;
    stop();
    printf("hello %s\n", name);
}
// One key, that isn't shown
static void key(void)
{
    struct termios before, now;
    tcgetattr(0, &before);
    now = before;
    now.c_lflag &= ~(ECHO | ICANON);
    tcsetattr(0, TCSANOW, &now);
    stop();
    printf("key?");
    fflush(stdout);
    int c = getchar();
    tcgetattr(0, &now);
    tcsetattr(0, TCSANOW, &before);
    printf("[%c] %s\n", c, now.c_lflag & ECHO ? "the echo is on" : "the echo is off");
}
static void wait_for(int n)
{
    signal(SIGINT, count);
    printf("waiting?");
    fflush(stdout);
    while (signals < n)
        pause();
    printf("%d signals\n", signals);
}
int main(int argc, char **argv)
{
    setvbuf(stdout, 0, _IOLBF, 0);
    if (argc > 1 && argv[1][0] == 'a')
        ask();
    if (argc > 1 && argv[1][0] == 'k')
        key();
    if (argc > 1 && argv[1][0] == 'w')
        wait_for(1);
    return 0;
}
