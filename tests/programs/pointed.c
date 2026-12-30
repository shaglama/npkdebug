// Pointers that move, for expressions that depend on several places.
#include <stdio.h>
struct link { int value; struct link *next; } third = {3, 0}, second = {2, &third}, first = {1, &second};
int a, b, *p = &a;
struct link *head = &first;
struct small { unsigned low : 3, high : 5; } flags;
double ratio;
char *text = "one";
static void change(int *to, int by) { *to += by; }
int main(void)
{
    *p = 1;
    p = &b;
    a = 2;
    *p = 3;
    change(p, 4);
    second.value = 5;
    head = head->next;
    third.value = 6;
    flags.low = 5;
    flags.high = 9;
    ratio = 1.5;
    text = "two";
    p = 0;
    p = &a;
    a = 7;
    printf("%d %d %d\n", a, b, head->next->value);
    return 0;
}
