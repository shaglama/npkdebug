/* Runs each cell of cells.S with random registers and memory, and says what was left of them (tests/made.py, AT-20).
 *
 *     cells ROUNDS SEED WAYS [CELL]
 *
 * A line for each cell has the sum of all its rounds. With CELL there's only that one, and a line for each round has everything.
 *
 * WAYS is a file that says which rounds come when. Without such a file it's made, and that's all: a jump can't stay where an instruction
 * that it covers has faulted, so those rounds come last, and only a few of them. A round that reads what lies below the stack is left out,
 * for there nothing stays as it is. */
#define _GNU_SOURCE
#include <cpuid.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <ucontext.h>

#define ARENA 0x10000000ul /* tests/made.py knows it too */
#define ROOM 8192 /* a page for data and one for the stack */
#define DATA 4096
#define BELOW 128 /* what a function may use below its stack. Further down nothing stays as it is */

extern void *const cell_table[];
extern const long cell_count;
extern char pads[], away[], stack_end[];
extern uint64_t regs_in[17], regs_out[18], pad;
extern uint8_t vectors_in[4096], vectors_out[4096];
extern uint32_t vectors_mask;
void enter(const void *cell);

static uint64_t state;
static uint64_t next(void)
{
    uint64_t z = (state += 0x9e3779b97f4a7c15ul);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ul;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebul;
    return z ^ (z >> 31);
}

static uint8_t *const arena = (uint8_t *)ARENA, fresh[ROOM];
static struct { uint64_t signal, code, address, trap, error; } fault;
static uint32_t high_at, mask_at, zmm_at, more_at;

/* Something that a register could have: an address in the arena or of a pad, or a number of some size. */
static uint64_t some(void)
{
    uint64_t v = next();
    switch (next() % 8) {
    case 0: case 1: case 2: return ARENA + DATA / 4 + v % (DATA / 2);
    case 3: return (uint64_t)pads + v % 16 * 16;
    case 4: return v % 65;
    case 5: return -(v % 65);
    case 6: return (uint32_t)v | 0x80000000; /* not near the program, for there the debugger has its page */
    default: return v;
    }
}

static void fell(int signal, siginfo_t *info, void *context)
{
    static const int order[16] = { REG_RAX, REG_RCX, REG_RDX, REG_RBX, REG_RSP, REG_RBP, REG_RSI, REG_RDI, REG_R8, REG_R9, REG_R10, REG_R11, REG_R12, REG_R13, REG_R14, REG_R15 };
    greg_t *r = ((ucontext_t *)context)->uc_mcontext.gregs;
    fault.signal = signal;
    fault.code = info->si_code;
    fault.address = (uint64_t)info->si_addr;
    fault.trap = r[REG_TRAPNO];
    fault.error = r[REG_ERR];
    for (int i = 0; i < 16; i++)
        regs_out[i] = r[order[i]];
    regs_out[16] = r[REG_EFL];
    regs_out[17] = r[REG_RIP];
    r[REG_RSP] = (greg_t)stack_end;
    r[REG_RIP] = (greg_t)away;
    r[REG_EFL] = 0x202;
}

static void prepare(void)
{
    for (int i = 0; i < ROOM; i += 8) {
        uint64_t v = i < DATA || i % 3 == 0 ? some() : ARENA + i;
        memcpy(fresh + i, &v, 8);
    }
    memcpy(arena, fresh, ROOM);
    for (int i = 0; i < 16; i++)
        regs_in[i] = some();
    regs_in[4] = ARENA + DATA + DATA / 2 + next() % (DATA / 4) / 16 * 16 + (next() % 8 ? 0 : next() % 16);
    regs_in[16] = 0x202 | (next() & 0xcd5);
    /* The registers of the x87, and the wide ones: some have numbers of some size in them, in all widths */
    vectors_in[4] = next();
    vectors_in[3] = next() % 8 << 3;
    for (int i = 32; i < 416; i += 4) {
        uint32_t v = next();
        float f = (float)(int32_t)v / (1 << next() % 31);
        memcpy(vectors_in + i, next() % 2 ? (void *)&v : (void *)&f, 4);
    }
    for (int i = 0; i < 256; i += 8) {
        uint64_t v = some(), w = some(), x = some(), y = some();
        memcpy(vectors_in + high_at + i, &v, 8);
        if (vectors_mask & 0x80) {
            memcpy(vectors_in + zmm_at + 2 * i, &w, 8);
            memcpy(vectors_in + more_at + 2 * i, &x, 8);
            memcpy(vectors_in + more_at + 512 + 2 * i, &y, 8);
            if (i < 64)
                memcpy(vectors_in + mask_at + i, &x, 8);
        }
    }
    memset(vectors_out, 0, sizeof vectors_out);
    memset(&fault, 0, sizeof fault);
    memset(regs_out, 0, sizeof regs_out);
    pad = 99;
}

static uint64_t sum_of(uint64_t sum, const void *from, size_t n)
{
    for (size_t i = 0; i + 8 <= n; i += 8) {
        uint64_t v;
        memcpy(&v, (const char *)from + i, 8);
        sum = (sum ^ v) * 0x100000001b3ul;
        sum ^= sum >> 29;
    }
    return sum;
}

__attribute__((noinline)) void finished(void) { __asm__ volatile("nop\n\tnop\n\tnop\n\tnop\n\tnop"); }

/* One round. `other` puts something else below the stack: numbers that most comparisons tell apart. */
static uint64_t round_of(long i, int k, uint64_t seed, int other)
{
    state = seed * 1000003 + i * 4099 + k;
    prepare();
    static const uint64_t others[] = { 0, 0x5bd1e9955bd1e995ul, 0x7f7f7f7f7f7f7f7ful, 0x8080808080808080ul, 0xff7ffffffff7fffful };
    if (other)
        for (long j = DATA / 8; j < ((long)(regs_in[4] - ARENA) - BELOW) / 8; j++)
            ((uint64_t *)arena)[j] = other == 1 ? ((uint64_t *)arena)[j] ^ others[1] : others[other];
    enter(cell_table[i]);
    /* Where the x87 was last is another place for what was moved, and nobody asks */
    memset(vectors_out + 6, 0, 18);
    memset(vectors_out + 464, 0, 48 + 64);
    /* A call that fails has left its address already when it was moved. It would have written there anyway */
    if (fault.signal != 0 && regs_out[4] - ARENA - 8 <= ROOM - 8)
        memset(arena + (regs_out[4] - ARENA - 8), 0, 8);
    long stack = (regs_in[4] - ARENA - BELOW + 7) / 8 * 8;
    uint64_t sum = sum_of(sum_of(14695981039346656037ul, regs_out, sizeof regs_out), &fault, sizeof fault);
    sum = sum_of(sum_of(sum, arena, DATA), arena + stack, ROOM - stack);
    return sum_of(sum_of(sum, vectors_out, sizeof vectors_out), &pad, 8);
}

static void tell(int k)
{
    printf("round %d pad %lu signal %lu code %lu address %lx trap %lu error %lx\n ", k, pad, fault.signal, fault.code, fault.address, fault.trap, fault.error);
    for (int j = 0; j < 18; j++)
        printf(" %lx", regs_out[j]);
    printf("\n  in");
    for (int j = 0; j < 17; j++)
        printf(" %lx", regs_in[j]);
    for (long j = 0; j < ROOM; j += 8)
        if ((j < DATA || j >= (long)(regs_in[4] - ARENA) - BELOW) && memcmp(arena + j, fresh + j, 8) != 0)
            printf("\n  memory %lx: %lx", j, *(uint64_t *)(arena + j));
    printf("\n  wide %lx\n", sum_of(1, vectors_out, sizeof vectors_out));
}

int main(int argc, char **argv)
{
    int rounds = atoi(argv[1]), only = argc > 4 ? atoi(argv[4]) : -1;
    uint64_t seed = strtoull(argv[2], 0, 0);
    uint32_t a, b, c, d;
    static char handlers[65536];
    stack_t own = { handlers, 0, sizeof handlers };
    struct sigaction s = { .sa_sigaction = fell, .sa_flags = SA_SIGINFO | SA_ONSTACK | SA_NODEFER };

    /* Nothing is in front of the arena or behind it */
    if (mmap(arena - 65536, 65536 * 3, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0) == MAP_FAILED || mprotect(arena, ROOM, PROT_READ | PROT_WRITE) != 0)
        return 2;
    sigaltstack(&own, 0);
    sigaction(SIGSEGV, &s, 0);
    sigaction(SIGBUS, &s, 0);
    sigaction(SIGFPE, &s, 0);
    sigaction(SIGILL, &s, 0);
    __asm__("xgetbv" : "=a"(a), "=d"(d) : "c"(0));
    vectors_mask = a & 0xe7;
    __cpuid_count(13, 2, a, b, c, d); high_at = b;
    __cpuid_count(13, 5, a, b, c, d); mask_at = b;
    __cpuid_count(13, 6, a, b, c, d); zmm_at = b;
    __cpuid_count(13, 7, a, b, c, d); more_at = b;
    vectors_in[0] = 0x7f, vectors_in[1] = 3;     /* the control word of the x87, and MXCSR: no exception comes */
    vectors_in[24] = 0x80, vectors_in[25] = 0x1f;
    vectors_in[512] = vectors_mask;
    enum { LATE = 1, NEVER = 2 };
    static uint8_t ways[1024][128];
    FILE *f = fopen(argv[3], "rb");
    int looks = f == 0;
    if (rounds > 128 || cell_count > 1024 || (f != 0 && fread(ways, 1, sizeof ways, f) != sizeof ways))
        return 3;
    for (long i = 0; i < cell_count; i++) {
        uint64_t sum = 0;
        int done = 0, illegal = 0, lates = 0;
        if (only >= 0 && i != only)
            continue;
        for (int n = 0; n < (looks ? rounds : 2 * rounds); n++) {
            int k = n % rounds;
            /* What this processor doesn't have is always the same */
            if (done == 4 && illegal == 4)
                break;
            if (!looks && (ways[i][k] == NEVER || (ways[i][k] == LATE) != (n >= rounds) || (n >= rounds && ++lates > 2)))
                continue;
            uint64_t one = round_of(i, k, seed, 0);
            done++;
            illegal += fault.signal == SIGILL;
            if (looks) {
                ways[i][k] = fault.signal != 0 && regs_out[17] - (uint64_t)cell_table[i] - 1 < 4 ? LATE : 0;
                for (int other = 1; other < 5 && ways[i][k] != NEVER; other++)
                    if (round_of(i, k, seed, other) != one)
                        ways[i][k] = NEVER;
            }
            sum = sum_of(sum, &one, 8);
            if (only >= 0)
                tell(k);
        }
        printf("%ld %016lx %d\n", i, sum, done);
    }
    /* What the program may do with its memory is the same too. The debugger's first system call comes before its first instruction */
    __cpuid_count(7, 0, a, b, c, d);
    if (c & 16)
        __asm__("rdpkru" : "=a"(a), "=d"(d) : "c"(0));
    printf("keys %x\n", c & 16 ? a : 0);
    fflush(stdout);
    if (looks && ((f = fopen(argv[3], "wb")) == 0 || fwrite(ways, 1, sizeof ways, f) != sizeof ways || fclose(f) != 0))
        return 4;
    finished();
    return 0;
}
