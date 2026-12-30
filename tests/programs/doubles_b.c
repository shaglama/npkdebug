// See doubles.c
int helper(int n) { return n * 3; }
static int both(int n) { return n * 7; }
int use_b(int n) { return helper(n) + both(n); }
