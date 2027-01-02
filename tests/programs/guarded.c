// Pages that nobody may touch, as the C library puts one in front of a thread's stack (MADV_GUARD_INSTALL, since Linux 6.13). One of them
// is opened again, and has something in it at the end (WP-47).
#include <string.h>
#include <sys/mman.h>
int main(void)
{
    int opened = 0;
    char *m = mmap(0, 4 * 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    memset(m, 7, 4 * 4096);
    madvise(m + 4096, 2 * 4096, 102);
    opened = 1;
    madvise(m + 4096, 4096, 103);
    m[4096] = 5;
    return opened - 1;
}
