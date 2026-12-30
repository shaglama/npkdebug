// Memory that changes: by the program, by a function that ends, and by the kernel.
#include <unistd.h>
int plain, twice[4];
char buffer[8] = "before";
struct { int first, second; } two;
static int local(int n)
{
    int kept = n;
    kept += 1;
    kept += 2;
    return kept;
}
int main(void)
{
    int ends[2], sum = 0;
    plain = 1;
    plain = 1;
    plain = 2;
    twice[2] = 5;
    two.second = 6;
    sum += local(3);
    sum += plain;
    if (pipe(ends) || write(ends[1], "after", 6) != 6)
        return 1;
    if (read(ends[0], buffer, 6) != 6)
        return 2;
    return sum == 8 ? 0 : 3;
}
