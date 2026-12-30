// See doubles.c
static int helper(int n) { return n * 2; }
static int both(int n) { return n * 5; }
// The C library has a function of this name
static int listen(int n) { return n * 9; }
int use_a(int n) { return helper(n) + both(n) + listen(n); }
