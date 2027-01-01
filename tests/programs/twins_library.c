// What the library has for others (see twins.c).
__attribute__((visibility("hidden"))) int own(int n);
int from_library(int n)
{
    return own(40) + n;
}
