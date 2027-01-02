// It notes each change of its variables itself: the line, and what was there before and afterwards. So what npkdebug says of a recording can
// be checked against that (tests/logged.py, WP-49). What it does depends on the number that it's given.
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

enum { WHOLE, WIDE, SMALL, SECOND, REAL, KEPT, ENTERS, LEAVES };
struct note { int what, line, call; long was, is; } notes[20000];
int count, calls_, place, ends[2];
int whole;
long wide;
signed char small;
struct { int first[2]; int second[3]; char name[9]; } group;
double real;
long spread[64];

static void tell(int what, int line, int call, long was, long is)
{
    if (was != is)
        notes[count++] = (struct note){what, line, call, was, is};
}
#define SET(WHAT, PLACE, VALUE) do { long was_ = (long)(PLACE); PLACE = (VALUE); tell(WHAT, __LINE__, 0, was_, (long)(PLACE)); } while (0)

static uint64_t chance;
static int any(int below) { chance = chance * 6364136223846793005u + 1442695040888963407u; return (int)((chance >> 33) % below); }

static void rings(int s) { SET(WHOLE, whole, whole + s); }
static void looks(void) { place++; }

// The variable belongs to this call, and there may be others of the same function at the same time.
static long deep(int n, long with)
{
    int call = ++calls_;
    long kept = with;
    notes[count++] = (struct note){ENTERS, __LINE__, call, n, with};
    notes[count++] = (struct note){KEPT, __LINE__ - 2, call, 0, kept};
    for (int i = any(4); i > 0; i--) {
        long was = kept;
        kept += any(3); tell(KEPT, __LINE__, call, was, kept);
        was = kept;
        if (n > 0 && any(3) == 0) {
            kept = deep(n - 1, kept + 1); tell(KEPT, __LINE__, call, was, kept);
        }
    }
    if (any(4) == 0)
        looks();
    notes[count++] = (struct note){LEAVES, __LINE__, call, n, kept * 2};
    return kept * 2;
}

static void changes(void)
{
    int *there = any(2) ? &whole : &group.second[1];
    long was;
    int is;
    switch (any(14)) {
    case 0: SET(WHOLE, whole, any(5)); break;
    case 1: SET(WIDE, wide, (unsigned long)wide * 3 + any(2)); break;
    case 2: SET(SMALL, small, small - any(3)); break;
    case 3: SET(SECOND, group.second[1], any(1000)); break;
    case 4: SET(REAL, real, real + any(3)); break;
    case 5: SET(there == &whole ? WHOLE : SECOND, *there, any(9)); break;
    case 6:                                                 // one instruction that writes many times
        was = group.second[1];
        __asm__ volatile("rep stosl" : : "D"(group.second), "c"(3L), "a"(any(3)) : "memory"); tell(SECOND, __LINE__, 0, was, group.second[1]);
        break;
    case 7:                                                 // the kernel writes
        is = any(100);
        was = whole;
        if (write(ends[1], &is, sizeof is) != sizeof is || read(ends[0], &whole, sizeof whole) != sizeof whole)
            _exit(3);
        tell(WHOLE, 0, 0, was, whole);
        break;
    case 8:                                                 // the C library does
        was = wide;
        memset(&wide, any(3), sizeof wide);
        tell(WIDE, 0, 0, was, wide);
        break;
    case 9: raise(SIGUSR1); break;
    case 10: looks(); break;
    case 11:                                                // what's around it isn't meant
        group.second[0]++, group.second[2]--, spread[any(64)]++;
        memset(group.name, 'a' + any(26), 8);
        break;
    case 12: was = whole; __asm__ volatile("lock xaddl %0, %1" : "=r"(is), "+m"(whole) : "0"(any(3)) : "cc"); tell(WHOLE, __LINE__, 0, was, whole); break;
    default: was = wide; wide = deep(any(4), any(50)); tell(WIDE, __LINE__, 0, was, wide); break;
    }
}
static void ready(void) { place = 0; }
static void done(void) { place = -1; }

int main(int argc, char **argv)
{
    chance = argc > 1 ? strtoul(argv[1], 0, 0) : 1;
    signal(SIGUSR1, rings);
    if (pipe(ends))
        return 1;
    ready();
    for (int i = argc > 2 ? atoi(argv[2]) : 100; i > 0; i--)
        changes();
    done();
    for (int i = 0; i < count; i++)
        printf("note %d %d %d %ld %ld\n", notes[i].what, notes[i].line, notes[i].call, notes[i].was, notes[i].is);
    return 0;
}
