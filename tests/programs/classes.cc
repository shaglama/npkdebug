// C++: names, classes, references, templates, exceptions.
#include <stdexcept>
#include <string>
#include <vector>
namespace zoo {
struct Animal {
    int legs = 4;
    static int count;
    virtual ~Animal() = default;
    virtual const char *sound() const { return "?"; }
    int walk(int steps) { return legs * steps; }
    int walk(double miles) { return int(miles * 1000); }
};
int Animal::count = 2;
struct Dog : Animal {
    std::string name = "Rex";
    const char *sound() const override { return "woof"; }
};
template <typename T, int N> struct Box { T items[N]; T first() const { return items[0]; } };
}
enum class Mode : char { Off, On = 7 };
template <typename T> T largest(T a, T b) { return a > b ? a : b; }
static int risky(int n)
{
    if (n > 2)
        throw std::runtime_error("too many");
    return n;
}
int main()
{
    zoo::Dog dog;
    zoo::Animal &animal = dog;
    zoo::Animal *pointer = &dog;
    zoo::Box<int, 3> box = {{1, 2, 3}};
    std::vector<int> numbers = {10, 20, 30};
    Mode mode = Mode::On;
    int answer = largest(3, 4) + (int)largest(2.5, 1.5) + animal.walk(2) + pointer->walk(0.5) + box.first() + numbers[1] + (int)mode;
    try {
        answer += risky(3);
    } catch (const std::exception &e) {
        answer += e.what()[0];
    }
    return answer & 1;
}
