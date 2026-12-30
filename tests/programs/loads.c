// Opens a library while it runs.
#include <dlfcn.h>
#include <stdio.h>
int main(int argc, char **argv)
{
    void *h = dlopen(argc > 1 ? argv[1] : "./plugin.so", RTLD_NOW);
    if (!h)
        return 1;
    int (*f)(int) = (int (*)(int))dlsym(h, "plugin_entry");
    int r = f(4);
    dlclose(h);
    return r;
}
