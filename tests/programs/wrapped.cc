// Values of the C++ library inside of each other: pointers to containers, optional containers, iterators, times and paths.
#include <any>
#include <atomic>
#include <chrono>
#include <filesystem>
#include <list>
#include <map>
#include <memory>
#include <optional>
#include <set>
#include <string>
#include <tuple>
#include <utility>
#include <variant>
#include <vector>
namespace fs = std::filesystem;
typedef std::map<std::string, std::vector<std::string>> Index;
struct Thing {
    std::string s;
};
template <class T> struct Box {
    T t;
};
enum E { A, B };
static void stop() {}
static void paths() {
    fs::path at_root = "/", one = "a", two = "a/b", slash = "a/", dots = "../x", host = "//host/x", dir = "/a", empty,
             deep = "/usr/lib/x86/y.so", with_suffix = "file.txt";
    std::vector<fs::path> several = {"/", "a/b"};
    std::optional<std::vector<int>> ov = std::vector<int>{1};
    std::optional<std::map<int, int>> om = std::map<int, int>{{1, 2}};
    std::optional<std::pair<int, int>> op = std::make_pair(1, 2);
    std::optional<std::tuple<int>> ot = std::make_tuple(1);
    std::any am = std::map<int, int>{{1, 2}}, ao = std::optional<int>(3), as = std::string("s"), av = std::vector<std::string>{"q"};
    std::variant<int, std::vector<int>> vv = std::vector<int>{4};
    std::variant<int, std::string> bad = 1;
    std::optional<fs::path> opath = fs::path("p/q");
    std::optional<std::vector<int>> none;
    stop();
}
int main() {
    auto us = std::make_unique<std::string>("x");
    auto ss = std::make_shared<std::vector<std::string>>();
    std::unique_ptr<Thing> t;
    std::shared_ptr<const int> ci = std::make_shared<int>(3);
    std::atomic<E> ae = B;
    std::atomic<long *> al = nullptr;
    std::any a = std::vector<int>{1, 2}, b = 2.5, c = Thing{"q"}, d = std::make_pair(1, 2), e = 'c';
    Index index = {{"k", {"a"}}};
    std::unique_ptr<Index> pi = std::make_unique<Index>(index);
    std::optional<Thing> ot = Thing{"z"};
    std::optional<std::optional<int>> oo = std::optional<int>(4);
    std::list<int> l = {1};
    std::list<int>::const_iterator lci = l.cbegin();
    std::list<int>::reverse_iterator lr = l.rbegin();
    std::vector<int> v = {1, 2};
    auto vr = v.rbegin();
    std::set<std::string> s = {"s"};
    auto si = s.begin();
    std::chrono::minutes m(5);
    std::chrono::microseconds u(6);
    std::chrono::days dd(7);
    std::chrono::weeks w(8);
    std::chrono::years y(9);
    std::chrono::months mo(2);
    std::chrono::duration<double, std::milli> dm(1.25);
    std::chrono::system_clock::time_point now(std::chrono::duration_cast<std::chrono::system_clock::duration>(std::chrono::nanoseconds(1700000000123456789)));
    std::chrono::sys_days sd = std::chrono::year(2020) / 1 / 2;
    std::chrono::steady_clock::time_point st(std::chrono::nanoseconds(7));
    Box<std::vector<int>> box = {{5}};
    std::vector<Box<int>> boxes = {{1}, {2}};
    const std::vector<int> cv = {3};
    std::vector<int> &rv = v;
    std::vector<int> &&rr = std::move(v);
    std::vector<int> av[2] = {{1}, {2, 3}};
    std::vector<int *> vp = {&av[0][0]};
    std::vector<const char *> vc = {"p"};
    std::vector<char> chars = {'a', 'b'};
    std::vector<unsigned char> bytes = {1, 2};
    std::vector<double> reals = {1.5};
    std::vector<E> es = {A, B};
    std::map<const char *, E> me = {{"m", B}};
    std::tuple<std::vector<int>, std::tuple<int, int>> tt = {{1}, {2, 3}};
    std::pair<std::string, std::pair<int, int>> pp = {"a", {1, 2}};
    std::map<int, std::map<int, int>> mm = {{1, {{2, 3}}}};
    std::vector<std::vector<int>> vv = {{}, {}, {}};
    std::string str = "str", *ps = &str;
    const std::string cs = "cs";
    std::vector<std::string> *pvs = nullptr;
    stop();
    paths();
    return 0;
}
