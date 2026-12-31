// Exceptions: thrown, thrown again, caught by their type and by dots, and one that nobody catches.
#include <stdexcept>
struct Own {
    int code;
};
static int depth;
static void low(int n) {
    if (n == 1) throw 7;
    if (n == 2) throw Own{5};
    if (n == 3) throw std::runtime_error("bad");
    if (n == 4) throw "text";
    depth++;
}
static int middle(int n) {
    try {
        low(n);
    } catch (int &e) { return e; } catch (const Own &e) {
        throw;
    }
    return 0;
}
static int stop(int n) { return n; }
static void fails() { throw 9; }
int main() {
    int got = 0;
    for (int i = 0; i < 5; i++) {
        try {
            got += middle(i);
        } catch (const std::exception &e) { got += e.what()[0]; } catch (const Own &e) {
            got += e.code;
        } catch (...) { got++; }
    }
    if (got < 0) fails();
    return stop(got) > 100;
}
