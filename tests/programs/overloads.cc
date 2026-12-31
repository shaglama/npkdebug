// Functions with one name, among them one with another.
int f(int a) { return a; }
int f(char a) { return a; }
int g(int a) { return a; }
int f(long a) { return a; }
int f(double a) { return a; }
int aa(double a) { return a; }
int f(float a) { return a; }
int main() { return f(1) + f('a') + f(1L) + f(2.0) + f(2.0f) + g(1) + aa(1); }
