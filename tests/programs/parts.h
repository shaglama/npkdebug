/* Shared by parts.c, parts_one.c and parts_two.c: a program of several files, with the same static names in each. */
struct shared {
    int number;
    const char *word;
};
struct only_declared;

extern int common;
int one(struct shared *s);
int two(int n);

static inline int in_a_header(int n)
{
    int doubled = n + n;
    return doubled;
}
