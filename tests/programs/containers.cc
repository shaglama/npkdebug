// The containers of the C++ library, empty and full, for the views.
#include <any>
#include <array>
#include <atomic>
#include <bitset>
#include <chrono>
#include <complex>
#include <deque>
#include <filesystem>
#include <forward_list>
#include <functional>
#include <initializer_list>
#include <list>
#include <map>
#include <memory>
#include <optional>
#include <queue>
#include <set>
#include <span>
#include <sstream>
#include <stack>
#include <string>
#include <string_view>
#include <system_error>
#include <thread>
#include <tuple>
#include <typeindex>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <variant>
#include <vector>
using namespace std::string_literals;
struct Point {
    int x, y;
    bool operator<(const Point &o) const { return x < o.x; }
    bool operator==(const Point &) const = default;
};
struct Shape {
    virtual ~Shape() = default;
    std::string name = "shape";
};
struct Circle : Shape {
    double radius = 2;
};
struct Hash {
    size_t operator()(const Point &p) const { return p.x; }
};
struct Holder {
    std::vector<int> inner;
    std::string title;
    std::map<int, int> index;
};
enum class Color { Red, Green };
static void stop() {}

static void with(std::initializer_list<int> list, const std::vector<int> &reference, std::vector<int> *pointer) { stop(); }
int main() {
    std::string text = "hello", empty, quoted = "a\"b\n\0c"s, longer(300, 'x');
    std::wstring wide = L"wide";
    std::u16string utf16 = u"six";
    std::u32string utf32 = U"thirty";
    std::string_view view = "a view", no_view;
    std::vector<int> numbers = {1, 2, 3}, no_numbers;
    numbers.reserve(8);
    std::vector<std::string> words = {"one", "two"};
    std::vector<bool> flags = {true, false, true, true};
    std::vector<std::vector<int>> nested = {{1}, {2, 3}, {}};
    std::vector<Point> points = {{1, 2}, {3, 4}};
    std::vector<int> many(300, 7);
    std::array<int, 3> fixed = {4, 5, 6};
    std::array<std::string, 2> fixed_words = {"a", "b"};
    std::array<int, 0> nothing;
    std::deque<int> queue_ = {1, 2, 3}, no_queue;
    for (int i = 0; i < 300; i++) queue_.push_back(i);
    std::list<int> chain = {7, 8, 9}, no_chain;
    std::list<std::string> chain_words = {"x", "y"};
    std::forward_list<int> forward = {1, 2}, no_forward;
    std::map<int, std::string> ages = {{1, "one"}, {2, "two"}, {3, "three"}}, no_ages;
    std::map<std::string, Point> places = {{"home", {1, 2}}, {"work", {3, 4}}};
    std::multimap<int, int> multi = {{1, 10}, {1, 11}};
    std::set<int> unique_ = {3, 1, 2}, no_set;
    std::multiset<char> letters = {'b', 'a', 'b'};
    std::set<Point> point_set = {{5, 6}};
    std::unordered_map<int, int> hashed = {{1, 100}}, no_hashed;
    std::unordered_map<std::string, int> hashed_words = {{"k", 1}};
    std::unordered_set<int> hashed_set = {42};
    std::unordered_multimap<int, int> hashed_multi = {{1, 2}};
    std::unordered_set<Point, Hash> hashed_points = {{7, 8}};
    std::unordered_multiset<int> hashed_multiset = {5};
    std::stack<int> pile;
    pile.push(1);
    pile.push(2);
    std::queue<int> line;
    line.push(3);
    std::priority_queue<int> priority;
    priority.push(4);
    priority.push(9);
    std::pair<int, std::string> couple = {1, "pair"};
    std::tuple<int, double, std::string> triple = {1, 2.5, "three"};
    std::tuple<> no_tuple;
    std::tuple<int> single = {9};
    std::optional<int> maybe = 5, not_at_all;
    std::optional<std::string> maybe_text = "yes";
    std::variant<int, std::string, double> either = "text", either_number = 3;
    std::variant<std::monostate, int> mono;
    std::any anything = 42, any_text = "s"s, no_any;
    std::unique_ptr<int> owner = std::make_unique<int>(11), no_owner;
    std::unique_ptr<int[]> owned_array(new int[3]{1, 2, 3});
    std::unique_ptr<Shape> shape = std::make_unique<Circle>();
    std::unique_ptr<FILE, int (*)(FILE *)> file(stdin, fclose);
    std::shared_ptr<int> shared = std::make_shared<int>(12), no_shared, other = shared;
    std::weak_ptr<int> weak = shared, no_weak;
    std::shared_ptr<Shape> shared_shape = std::make_shared<Circle>();
    std::bitset<8> bits("10010110"), no_bits;
    std::bitset<100> wide_bits;
    wide_bits[70] = 1;
    std::atomic<int> counter = 3;
    std::atomic<bool> flag = true;
    std::atomic<Point *> atom_pointer = nullptr;
    std::complex<double> complex_ = {1, 2};
    std::function<int(int)> call = [](int i) { return i; }, no_call;
    std::reference_wrapper<int> wrapped = *owner;
    std::vector<int>::iterator it = numbers.begin(), end_ = numbers.end();
    std::vector<int>::const_iterator cit = numbers.cbegin();
    std::map<int, std::string>::iterator map_it = ages.begin();
    std::set<int>::iterator set_it = unique_.begin();
    std::list<int>::iterator list_it = chain.begin();
    std::deque<int>::iterator deque_it = queue_.begin();
    std::unordered_map<int, int>::iterator hash_it = hashed.begin();
    std::vector<bool>::iterator flag_it = flags.begin();
    std::forward_list<int>::iterator forward_it = forward.begin();
    std::vector<int>::iterator no_it;
    std::chrono::seconds seconds(90);
    std::chrono::milliseconds millis(1500);
    std::chrono::duration<double> real_seconds(1.5);
    std::chrono::nanoseconds nanos(3);
    std::chrono::hours hours(2);
    std::chrono::duration<int, std::ratio<7, 3>> odd_unit(4);
    std::chrono::sys_seconds moment(std::chrono::seconds(1700000000));
    std::chrono::year_month_day date = std::chrono::year(2024) / 2 / 29;
    std::chrono::steady_clock::time_point tick(std::chrono::nanoseconds(55));
    std::chrono::weekday day(3);
    std::chrono::month month(5);
    std::span<int> window(numbers.data(), 2);
    std::span<int, 3> fixed_window(fixed);
    std::filesystem::path path = "/usr/include/stdio.h", no_path;
    std::error_code error = std::make_error_code(std::errc::no_such_file_or_directory), no_error;
    std::error_condition condition = std::errc::invalid_argument;
    std::ostringstream stream;
    stream << "out";
    std::exception_ptr no_exception;
    std::type_index type = typeid(int);
    std::thread::id no_thread;
    std::pair<const char *, int> plain_pair = {"p", 1};
    std::strong_ordering order = 1 <=> 2;
    std::partial_ordering partial = 1.0 <=> 1.0;
    Holder holder = {{1, 2}, "t", {{1, 2}}};
    std::map<int, std::vector<std::string>> deep = {{1, {"a", "b"}}, {2, {}}};
    std::vector<std::shared_ptr<int>> pointers = {shared, nullptr};
    std::vector<Color> colors = {Color::Green};
    std::map<Color, int> by_color = {{Color::Red, 1}};
    std::string *text_pointer = &text;
    const std::string &text_reference = text;
    std::string texts[2] = {"p", "q"};
    const char *plain = "plain";
    with({1, 2, 3}, numbers, &numbers);
    stop();
    return 0;
}
