#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
static void *add(Lmid_t where, const char *path)
{
    void *l = dlmopen(where, path, RTLD_NOW);
    if (!l) puts(dlerror());
    return l;
}
static void look(int step) { printf("step %d\n", step); }
int main(int argc, char **argv)
{
    const char *path = argc > 1 ? argv[1] : "./libcounter.so";
    void *a = add(LM_ID_BASE, path); look(1);
    void *b = add(LM_ID_NEWLM, path); look(2);
    Lmid_t own; dlinfo(b, RTLD_DI_LMID, &own);
    void *c = add(LM_ID_NEWLM, path); look(3);
    int (*count)(int) = (int (*)(int))dlsym(c, "count"); if (count) count(3);
    dlclose(b); look(4);
    void *d = add(LM_ID_NEWLM, path); look(5);
    dlclose(c); dlclose(d); dlclose(a); look(6);
    return 0;
}
