// What no recording can keep: each way is one of them. The program says what it did, for it has to go on without the recording.
#define _GNU_SOURCE
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <unistd.h>

static void *other(void *at)
{
    *(int *)at = 7;
    return 0;
}

int main(int argc, char **argv)
{
    const char *way = argc > 1 ? argv[1] : "";
    int said = 0;

    if (!strcmp(way, "thread")) {
        pthread_t t;
        pthread_create(&t, 0, other, &said);
        pthread_join(t, 0);
    }
    if (!strcmp(way, "shared")) {
        int *m = mmap(0, 4096, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANONYMOUS, -1, 0);
        *m = 7;
        said = *m;
    }
    if (!strcmp(way, "program"))
        execl("/bin/echo", "echo", "it did 7", (char *)0);
    if (!strcmp(way, "unknown"))
        said = syscall(1000) == -1 ? 7 : 1;
    if (!strcmp(way, "ring"))                                       // it's told that there's no such thing, and the recording goes on
        said = syscall(SYS_io_uring_setup, 4, 0) == -1 ? 7 : 1;
    printf("it did %d\n", said);
    return 0;
}
