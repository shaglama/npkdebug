// A program that reads a file and asks for its children, to see whether a copy of it disturbs either.
#include <errno.h>
#include <fcntl.h>
#include <sys/wait.h>
#include <unistd.h>
int sum, places[4], none;
static void read_on(int file)
{
    for (int i = 0; i < 4; i++) {
        char bytes[3] = {0};
        read(file, bytes, 3);
        sum = sum * 7 + bytes[0] + bytes[2];
        places[i] = lseek(file, 0, SEEK_CUR);
    }
}
int main(int argc, char **argv)
{
    alarm(15); // whoever makes it wait for ever is told so
    int file = open(argv[0], O_RDONLY);
    read_on(file);
    none = wait(0) < 0 && errno == ECHILD;
    int first = sum;
    lseek(file, 1, SEEK_SET);
    read_on(file);
    return (sum ^ first) & 63;
}
