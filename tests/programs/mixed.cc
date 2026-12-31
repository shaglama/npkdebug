// C++ and C in one program: each file's names are written in its own language.
struct Cpp {
    int a;
};
typedef Cpp cpp_t;
enum Tone { HIGH };
Cpp c;
cpp_t d;
Tone tone;
extern "C" int use(void);
Cpp *take(Cpp *x, Tone t) { return x; }
int main() { return use() + take(&c, tone)->a; }
