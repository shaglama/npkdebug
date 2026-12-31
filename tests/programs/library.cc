// The C++ library's own types, and a program that works with them: deep templates, bases, private members and typedefs.
#include <algorithm>
#include <any>
#include <array>
#include <atomic>
#include <bitset>
#include <chrono>
#include <deque>
#include <functional>
#include <iostream>
#include <list>
#include <map>
#include <memory>
#include <mutex>
#include <optional>
#include <set>
#include <sstream>
#include <string>
#include <string_view>
#include <thread>
#include <tuple>
#include <unordered_map>
#include <variant>
#include <vector>
struct Point {
    int x, y;
    bool operator<(const Point &o) const { return x < o.x; }
};
struct Node {
    std::string name;
    std::vector<std::unique_ptr<Node>> below;
    Node *up = nullptr;
    std::map<std::string, int> counts;
};
template <typename K, typename V> class Cache {
    std::unordered_map<K, V> all_;
    std::list<K> order_;
    size_t most_ = 3;

public:
    void put(const K &k, V v) {
        all_[k] = std::move(v);
        order_.push_back(k);
        if (order_.size() > most_) order_.pop_front();
    }
    size_t size() const { return order_.size(); }
    const V &at(const K &k) const { return all_.at(k); }
};
static int stop(int n) { return n; }
static int walk(const Node &node, const std::function<int(const Node &, int)> &each, int depth = 0) {
    int sum = each(node, depth);
    for (const auto &b : node.below)
        sum += walk(*b, each, depth + 1);
    return stop(sum);
}
int main() {
    std::string text = "a longer text than what fits";
    std::string small = "short";
    std::vector<int> numbers = {1, 2, 3};
    std::vector<bool> bits = {true, false, true};
    std::map<int, std::string> names = {{1, "one"}, {2, "two"}};
    std::set<Point> points = {{1, 2}, {3, 4}};
    std::unordered_map<std::string, int> ages = {{"ann", 3}};
    std::array<int, 3> fixed = {7, 8, 9};
    std::pair<int, char> pair = {1, 'c'};
    std::tuple<int, double, std::string> triple = {1, 2.5, "three"};
    std::optional<int> maybe = 5, not_there;
    std::variant<int, std::string> either = std::string("v");
    std::shared_ptr<Point> shared = std::make_shared<Point>(Point{5, 6});
    std::weak_ptr<Point> weak = shared;
    std::unique_ptr<Point> owned(new Point{7, 8});
    std::function<int(int)> twice = [&](int n) { return n * 2 + numbers[0]; };
    std::deque<int> queue = {4, 5};
    std::list<int> list = {6, 7};
    std::bitset<8> flags(5);
    std::string_view view = small;
    std::atomic<int> atom{3};
    std::any any = 4;
    std::chrono::seconds wait(3);
    std::ostringstream out;
    out << "out" << 3;
    std::mutex mutex;
    Node root{"root", {}, nullptr, {{"k", 1}}};
    root.below.push_back(std::make_unique<Node>(Node{"leaf", {}, &root, {}}));
    Cache<std::string, Point> cache;
    cache.put("p", {1, 1});
    auto it = names.begin();
    auto vi = numbers.begin();
    std::vector<std::vector<int>> grid(2, std::vector<int>(2, 1));
    int sum = walk(root, [&](const Node &n, int d) { return (int)n.name.size() + d + twice(1); });
    std::sort(numbers.begin(), numbers.end(), [](int a, int b) { return a > b; });
    std::cout << sum + cache.size() + cache.at("p").x + it->first + *vi + grid[1][1] + fixed[0] + pair.first + std::get<0>(triple) + *maybe + either.index() +
                     shared->x + weak.use_count() + owned->x + queue[0] + list.front() + flags.count() + view.size() + atom + wait.count() +
                     not_there.has_value() + bits[0] + points.size() + ages["ann"] + std::any_cast<int>(any) + text.size()
              << out.str() << "\n";
    return stop(0);
}
