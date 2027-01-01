// Says what it was given and where it runs, for whoever has started it.
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
int main(int argc, char **argv)
{
    char folder[4096], line[16];
    for (int i = 1; i < argc; i++)
        printf("argument %d: %s\n", i, argv[i]);
    printf("WORD: %s, PATH: %s\n", getenv("WORD"), getenv("PATH") ? "there" : "not there");
    printf("folder: %s\n", getcwd(folder, sizeof folder));
    fprintf(stderr, "caf\303\251\n");
    printf("read: %ld\n", (long)read(0, line, sizeof line));
    return argc + 40;
}
