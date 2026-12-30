// A library that's loaded several times, each time into a list of the dynamic linker's own (dlmopen).
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
static void *add(Lmid_t where, const char *path)
{
    void *l = dlmopen(where, path, RTLD_NOW);
    if (!l)
        puts(dlerror());
    return l;
}
static void look(int step)
{
    printf("step %d\n", step);
}
int main(void)
{
    // The library lies beside this program
    char path[4096];
    ssize_t n = readlink("/proc/self/exe", path, sizeof path - 20);
    path[n < 0 ? 0 : n] = 0;
    strcpy(strrchr(path, '/') + 1, "counter.so");
    void *a = add(LM_ID_BASE, path);
    look(1);
    void *b = add(LM_ID_NEWLM, path);
    look(2);
    void *c = add(LM_ID_NEWLM, path);
    look(3);
    int (*count)(int) = (int (*)(int))dlsym(c, "count");
    count(3);
    dlclose(b);
    look(4);
    void *d = add(LM_ID_NEWLM, path);
    look(5);
    dlclose(c);
    dlclose(d);
    dlclose(a);
    look(6);
    return 0;
}
