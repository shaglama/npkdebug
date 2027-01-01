// A program in two languages: names that mean something else in its other file, which is in C.
extern "C" int spoken(void);
static int class_ = 7;
struct here { int b, c; };
namespace n { int v = 3; }
here second;
int main()
{
    return spoken() + class_ + n::v + second.b;
}
