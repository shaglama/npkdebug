// The same functions called from C++, and some that give back the type of nullptr, which has no size there.
#include <cstddef>
extern "C" { int seven(void); int plus(int, int); int untyped(void); extern int cell; }
typedef void nix;
decltype(nullptr) none() { return nullptr; }
std::nullptr_t other(int) { return nullptr; }
nix gives_nix() {}
static void nothing(int) {}
std::nullptr_t nil;
decltype(nullptr) *nils;
int main()
{
    nothing(seven());
    none();
    other(1);
    gives_nix();
    return seven() + plus(1, 2) + untyped() + cell - 17;
}
