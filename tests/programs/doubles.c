// Functions of three files that have one name.
static int helper(int n) { return n * 4; }
static int both(int n) { return n * 8; }
extern int use_a(int), use_b(int);
int main(void) { return helper(1) + use_a(1) + use_b(1) + both(1); }
