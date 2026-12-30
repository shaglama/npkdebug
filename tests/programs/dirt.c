// Not a program to debug: a library that's loaded in front of one and leaves junk on the stack, where the program's
// variables are going to be. A case that shows one of them before it has a value gets another answer then.
__attribute__((constructor, noinline)) static void leave_junk(void)
{
    volatile unsigned char junk[32768];
    for (unsigned i = 0; i < sizeof junk; i++)
        junk[i] = 0xA5;
}
