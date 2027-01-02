// Calls functions that were written for an assembler. And a variable has two names, one of which has no place in the debug information.
extern int seven(void), plus(int, int), untyped(void), also_seven(void), cell;
extern int first;
extern int first;
int second = 4;
extern int first __attribute__((weak, alias("second")));
static int kept = 3;
static void nothing(int n) {}
int main(void)
{
    nothing(seven());
    return also_seven() + plus(1, 2) + untyped() + cell + first + second + kept - 28;
}
