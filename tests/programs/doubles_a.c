// See doubles.c
static int helper(int n) { return n * 2; }
static int both(int n) { return n * 5; }
int use_a(int n) { return helper(n) + both(n); }
