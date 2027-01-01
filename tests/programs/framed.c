// Optimized code that keeps a frame pointer. Of framed_lists.c the compiler knows where each variable is at any moment, and framed_plain.c
// has no variable at all.
int with_list(int);
void without(void);
void without2(void);
__attribute__((noinline)) int ext(int n) { return n + 1; }
void nothing(void) {}
void nothing2(void) {}
int main(void)
{
    without();
    without2();
    return with_list(1);
}
