// Each thread has variables of its own, also those of libraries: one that's there from the start, and others that are loaded later. A
// thread gets its copy of the later ones when it first asks for it, unless they're made for a fixed place. At the end one library is
// gone, and another has its number.
#include <dlfcn.h>
#include <errno.h>
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
extern __thread int lent;
__thread int own = 9;
static __thread char letter = 'm';
int lend(int);
static int (*lend_late)(int), (*lend_near)(int);
static void *opened;
static void *load(const char *name)
{
    // The libraries lie beside this program
    char path[4096];
    ssize_t n = readlink("/proc/self/exe", path, sizeof path - 20);
    path[n < 0 ? 0 : n] = 0;
    strcpy(strrchr(path, '/') + 1, name);
    opened = dlopen(path, RTLD_NOW);
    return dlsym(opened, "lend");
}
static void meet(void) { }
// Waits until the first thread sleeps in pthread_join, so that it's always in the same place when somebody looks.
static void let_it_sleep(void)
{
    char path[64], text[200], *behind;
    sprintf(path, "/proc/self/task/%d/stat", getpid());
    do {
        FILE *f = fopen(path, "r");
        text[0] = 0;
        fgets(text, sizeof text, f);
        fclose(f);
        behind = strrchr(text, ')');
    } while (!behind || behind[2] != 'S');
}
static void *work(void *arg)
{
    own = 11;
    letter = 'w';
    let_it_sleep();
    errno = 7;
    lend(10);
    meet();
    lend_late(20);
    lend_near(30);
    meet();
    return arg;
}
int main(void)
{
    pthread_t t;
    lend(1);
    lend_late = load("lending-late.so");
    void *first = opened;
    lend_near = load("lending-near.so");
    lend_late(2);
    errno = 5;
    pthread_create(&t, 0, work, 0);
    pthread_join(t, 0);
    meet();
    dlclose(first);
    int (*lend_far)(int) = load("lending-far.so");
    meet();
    lend_late = load("lending-late.so");
    lend_far(3);
    meet();
    lend_late(4);
    meet();
    return 0;
}
