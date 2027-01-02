// What comes into a program from outside, one way after the other, for a recording to keep (plan doc 05 §9). The first argument chooses.
// Each way calls `place` again and again with all that it knows so far, and that's where the tests compare.
#define _GNU_SOURCE
#include <cpuid.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <setjmp.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/epoll.h>
#include <sys/eventfd.h>
#include <sys/mman.h>
#include <sys/random.h>
#include <sys/resource.h>
#include <sys/select.h>
#include <sys/signalfd.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/time.h>
#include <sys/timerfd.h>
#include <sys/uio.h>
#include <sys/un.h>
#include <sys/utsname.h>
#include <sys/vfs.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include <x86intrin.h>

volatile unsigned long known;
volatile int places;
__attribute__((noinline)) void place(unsigned long more)
{
    known = known * 1099511628211u + more;
    places++;
}
static void bytes(const void *from, size_t n)
{
    unsigned long sum = 5381;
    for (size_t i = 0; i < n; i++)
        sum = sum * 33 + ((const unsigned char *)from)[i];
    place(sum);
}

// --- time and chance -----------------------------------------------------------------------------------------------------------------

static void clocks(void)
{
    for (int i = 0; i < 8; i++) {
        struct timespec now;
        struct timeval then;
        clock_gettime(i % 2 ? CLOCK_MONOTONIC : CLOCK_REALTIME, &now);
        gettimeofday(&then, 0);
        place(now.tv_nsec);
        place(then.tv_usec + time(0));
        clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &now);
        place(now.tv_nsec);
        usleep(200);
    }
}
static void ticking(void)
{
    unsigned a, b, c, d, who;
    unsigned long before = __rdtsc();
    for (int i = 0; i < 12; i++) {
        unsigned long now = __rdtsc();
        place(now - before);
        before = __rdtscp(&who);
        if (before < now)
            puts("time goes backwards");
    }
    __cpuid_count(7, 0, a, b, c, d);
    place(a + b + c + d);
    // Which processor it's on is in the answer to this, and in a place where the kernel keeps it for everybody
    __cpuid(1, a, b, c, d);
    place(b);
    __asm__("lsl %1, %0" : "=r"(who) : "r"(0x7b) : "cc");
    place(who);
}
static void chance(void)
{
    unsigned char b[300];
    for (int i = 0; i < 10; i++) {
        if (getrandom(b, sizeof b, 0) != sizeof b)
            puts("no chance");
        bytes(b, sizeof b);
        place(arc4random());
    }
    int f = open("/dev/urandom", O_RDONLY);
    place(read(f, b, 100));
    bytes(b, 100);
    close(f);
}

// --- memory ------------------------------------------------------------------------------------------------------------------------------

static char *kept;
__attribute__((constructor)) static void keeps(void)                // before anybody records it: a child would have only the first page
{
    kept = mmap(0, 3 * 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    memset(kept, 5, 3 * 4096);
    madvise(kept + 4096, 4096, MADV_WIPEONFORK);
    madvise(kept + 2 * 4096, 4096, MADV_DONTFORK);
}
static void memory(void)
{
    char *held[12];
    for (int i = 0; i < 12; i++) {                                // small ones and large ones, which have a mapping of their own
        size_t n = i % 3 ? 3000 * (i + 1) : 400000 + i * 10000;
        held[i] = malloc(n);
        memset(held[i], i + 1, n);
        bytes(held[i] + n / 2, 64);
    }
    for (int i = 0; i < 12; i += 2)
        free(held[i]);
    place((unsigned long)sbrk(0));
    char *m = mmap(0, 20 * 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    memset(m, 7, 20 * 4096);
    munmap(m + 4 * 4096, 4096);
    mprotect(m + 8 * 4096, 4096, PROT_READ);
    m[9 * 4096] = 9;
    madvise(m + 10 * 4096, 4096, MADV_DONTNEED);
    place(m[9 * 4096] + m[10 * 4096]);
    mmap(m + 12 * 4096, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED, -1, 0);
    place(m[11 * 4096] + m[12 * 4096]);                            // one is as it was, the other is new
    place(madvise(m + 14 * 4096, 2 * 4096, 102));                  // MADV_GUARD_INSTALL, since Linux 6.13: nobody can read them now
    place(madvise(m + 15 * 4096, 4096, 103));                      // and one is as good as new
    bytes(kept, 3 * 4096);
    char *grown = mmap(0, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    strcpy(grown, "it may move");
    grown = mremap(grown, 4096, 40 * 4096, MREMAP_MAYMOVE);
    grown[39 * 4096] = 3;
    bytes(grown, 40 * 4096);
    int f = open("/proc/self/exe", O_RDONLY);
    char *own = mmap(0, 8192, PROT_READ | PROT_WRITE, MAP_PRIVATE, f, 0);
    close(f);
    own[1] = 'e';
    bytes(own, 8192);
    place((unsigned long)m + (unsigned long)grown + (unsigned long)own);
}

// --- files ---------------------------------------------------------------------------------------------------------------------------------

static void files(void)
{
    char name[] = "/tmp/outside-XXXXXX", b[200] = "";
    int f = mkstemp(name);
    struct stat s;
    struct statfs fs;
    for (int i = 0; i < 6; i++) {
        struct iovec two[2] = {{"first ", 6}, {"second\n", 7}};
        place(writev(f, two, 2));
    }
    place(pread(f, b, 50, 3));
    bytes(b, sizeof b);
    lseek(f, 0, SEEK_SET);
    char left[10], right[30];
    struct iovec into[2] = {{left, sizeof left}, {right, sizeof right}};
    place(readv(f, into, 2));
    bytes(left, sizeof left);
    bytes(right, sizeof right);
    fstat(f, &s);
    place(s.st_ino + s.st_mtim.tv_nsec + s.st_size);
    statfs("/tmp", &fs);
    place(fs.f_bfree);
    ftruncate(f, 5);
    place(stat(name, &s) + s.st_size);
    place(stat("/nowhere/at/all", &s) + errno);
    close(f);
    unlink(name);
    DIR *d = opendir("/proc/self");
    int n = 0;
    for (struct dirent *e; (e = readdir(d)) && n < 10; n++)
        bytes(e->d_name, strlen(e->d_name));
    closedir(d);
    place(readlink("/proc/self/exe", b, sizeof b));
    place(getcwd(b, sizeof b) != 0);
    struct utsname u;
    uname(&u);
    bytes(&u, sizeof u);
    FILE *t = fopen("/proc/self/stat", "r");
    place(fgets(b, sizeof b, t) != 0);
    bytes(b, strlen(b));
    fclose(t);
}

// --- other processes ---------------------------------------------------------------------------------------------------------------------------

static void children(void)
{
    for (int i = 0; i < 5; i++) {
        int p[2], status;
        char b[64] = "";
        pipe(p);
        pid_t child = fork();
        if (child == 0) {
            dprintf(p[1], "%d says %ld", getpid(), random() + i);
            _exit(i);
        }
        close(p[1]);
        place(child);
        place(read(p[0], b, sizeof b));
        bytes(b, sizeof b);
        struct rusage used;
        place(wait4(child, &status, 0, &used) + WEXITSTATUS(status));
        bytes(&used, sizeof used);
        close(p[0]);
    }
    place(system("exit 3"));
    static volatile int lent[5000];                                 // a child that has the same memory writes there
    pid_t child = vfork();
    if (child == 0) {
        lent[4000] = getpid();
        _exit(0);
    }
    wait(0);
    place(lent[4000]);
}
static void sockets(void)
{
    int s[2];
    char b[100] = "";
    socketpair(AF_UNIX, SOCK_STREAM, 0, s);
    for (int i = 0; i < 4; i++) {
        struct iovec one = {"a message", 9}, into = {b, sizeof b};
        char side[CMSG_SPACE(sizeof(int))] = {}, got[CMSG_SPACE(sizeof(int))] = {};
        struct msghdr out = {.msg_iov = &one, .msg_iovlen = 1, .msg_control = side, .msg_controllen = sizeof side};
        struct cmsghdr *c = CMSG_FIRSTHDR(&out);
        *c = (struct cmsghdr){.cmsg_level = SOL_SOCKET, .cmsg_type = SCM_RIGHTS, .cmsg_len = CMSG_LEN(sizeof(int))};
        memcpy(CMSG_DATA(c), &s[0], sizeof(int));
        place(sendmsg(s[0], &out, 0));
        struct msghdr in = {.msg_iov = &into, .msg_iovlen = 1, .msg_control = got, .msg_controllen = sizeof got};
        place(recvmsg(s[1], &in, 0));
        bytes(b, sizeof b);
        bytes(got, sizeof got);
    }
    int kind;
    socklen_t n = sizeof kind;
    getsockopt(s[0], SOL_SOCKET, SO_SNDBUF, &kind, &n);
    place(kind);
    struct sockaddr_un a = {};
    n = sizeof a;
    getsockname(s[0], (void *)&a, &n);
    place(n);
    int u[2];
    socketpair(AF_UNIX, SOCK_DGRAM, 0, u);
    send(u[0], "one", 3, 0);
    send(u[0], "two", 3, 0);
    struct iovec parts[2] = {{b, 50}, {b + 50, 50}};
    struct mmsghdr many[2] = {{{.msg_iov = &parts[0], .msg_iovlen = 1}, 0}, {{.msg_iov = &parts[1], .msg_iovlen = 1}, 0}};
    place(recvmmsg(u[1], many, 2, 0, 0));
    place(many[0].msg_len + many[1].msg_len);
    bytes(b, sizeof b);
}
static void waiting(void)
{
    int e = epoll_create1(0), n = eventfd(0, 0), t = timerfd_create(CLOCK_MONOTONIC, 0);
    struct epoll_event one = {.events = EPOLLIN, .data.u64 = 11}, two = {.events = EPOLLIN, .data.u64 = 22}, got[4];
    epoll_ctl(e, EPOLL_CTL_ADD, n, &one);
    epoll_ctl(e, EPOLL_CTL_ADD, t, &two);
    struct itimerspec each = {{0, 1500000}, {0, 1500000}};
    timerfd_settime(t, 0, &each, 0);
    for (int i = 0; i < 6; i++) {
        unsigned long v = i + 1;
        if (i % 2)
            write(n, &v, 8);
        int k = epoll_wait(e, got, 4, 50);
        place(k);
        for (int j = 0; j < k; j++) {
            place(got[j].data.u64);
            read(got[j].data.u64 == 11 ? n : t, &v, 8);
            place(v);
        }
    }
    struct pollfd p[2] = {{n, POLLIN, 0}, {t, POLLIN, 0}};
    place(poll(p, 2, 20));
    place(p[0].revents + p[1].revents);
    fd_set r;
    FD_ZERO(&r);
    FD_SET(t, &r);
    struct timeval most = {0, 20000};
    place(select(t + 1, &r, 0, 0, &most));
    place(FD_ISSET(t, &r) + most.tv_usec);
}

// --- signals --------------------------------------------------------------------------------------------------------------------------------------

volatile int ticks;
volatile unsigned long came_at;                                     // where the program was when the last one came
static void ticks_on(int s, siginfo_t *i, void *c)
{
    came_at = ((ucontext_t *)c)->uc_mcontext.gregs[REG_RIP];
    if (++ticks == 40)                                              // who looks at each of them is slower than they come
        setitimer(ITIMER_REAL, &(struct itimerval){0}, 0);
    place(s);
}
static void ticks_for(int s)
{
    struct sigaction a = {.sa_sigaction = ticks_on, .sa_flags = SA_SIGINFO | SA_RESTART};
    sigaction(s, &a, 0);
}
static void rings_every(int time)                                   // some come while it computes, and some during a system call
{
    ticks_for(SIGALRM);
    struct itimerval each = {{0, time}, {0, time}};
    setitimer(ITIMER_REAL, &each, 0);
    unsigned long n = 0;
    while (ticks < 8) {
        for (volatile int i = 0; i < 2000; i++)
            n += i;
        getppid();                                                  // by then it has one at last
    }
    place(n);
    for (int i = 0; i < 10; i++)
        place(usleep(1500) + errno);
    each.it_value.tv_usec = each.it_interval.tv_usec = 0;
    setitimer(ITIMER_REAL, &each, 0);
}
static void alarms(void) { rings_every(3000); }
static void seldom(void) { rings_every(9000); }                     // then the program gets somewhere between two of them, whoever looks at it
static void computing(void)                                         // and here they come where nothing but the program itself goes on
{
    ticks_for(SIGALRM);
    struct itimerval once = {{0, 0}, {0, 30000}};
    unsigned long n = 0;
    for (int i = 1; i < 4; i++) {
        setitimer(ITIMER_REAL, &once, 0);
        while (ticks < i)
            n++;
        place(n);
    }
}
static jmp_buf out;
static void *where;
static void falls(int s, siginfo_t *i, void *c)
{
    ucontext_t *u = c;
    where = i->si_addr;
    place(s + u->uc_mcontext.gregs[REG_TRAPNO]);
    siglongjmp(out, s);
}
static void faults(void)
{
    static char other[65536];
    stack_t own = {.ss_sp = other, .ss_size = sizeof other};
    sigaltstack(&own, 0);
    struct sigaction a = {.sa_sigaction = falls, .sa_flags = SA_SIGINFO | SA_ONSTACK};
    sigaction(SIGSEGV, &a, 0);
    sigaction(SIGFPE, &a, 0);
    sigaction(SIGILL, &a, 0);
    sigaction(SIGUSR1, &a, 0);
    volatile int zero = 0;
    for (volatile int i = 0; i < 12; i++) {
        int s = sigsetjmp(out, 1);
        if (s) {
            place(s + (unsigned long)where % 4096);
            continue;
        }
        if (i % 4 == 0)
            *(volatile int *)(long)(i + 16) = 1;
        if (i % 4 == 1)
            zero = 5 / zero;
        if (i % 4 == 2)
            __asm__ volatile("ud2");
        raise(SIGUSR1);
    }
}
static void wanted(void)                                            // signals that are waited for, and come with words
{
    sigset_t some;
    sigemptyset(&some);
    sigaddset(&some, SIGUSR2);
    sigaddset(&some, SIGRTMIN + 3);
    sigprocmask(SIG_BLOCK, &some, 0);
    for (int i = 0; i < 5; i++) {
        siginfo_t what;
        struct timespec most = {1, 0};
        sigqueue(getpid(), i % 2 ? SIGUSR2 : SIGRTMIN + 3, (union sigval){.sival_int = i * 100});
        place(sigtimedwait(&some, &what, &most));
        place(what.si_value.sival_int + what.si_pid);
    }
    int f = signalfd(-1, &some, 0);
    kill(getpid(), SIGUSR2);
    struct signalfd_siginfo told;
    place(read(f, &told, sizeof told));
    place(told.ssi_signo + told.ssi_pid);
    ticks_for(SIGCHLD);
    for (int i = 0; i < 3; i++) {
        if (fork() == 0)
            _exit(0);
        while (wait(0) < 0 && errno == EINTR) { }
        place(ticks);
    }
}

// --- much of it -----------------------------------------------------------------------------------------------------------------------------------

__attribute__((target("avx2"))) static void spoils(int s)
{
    __asm__ volatile("vpcmpeqd %%ymm9, %%ymm9, %%ymm9" ::: "xmm9");
    place(s);
}
__attribute__((target("avx2"))) static void wide(void)               // registers that only the whole area of XSAVE has
{
    if (!__builtin_cpu_supports("avx2"))
        return;
    __m256i v = _mm256_set1_epi32(getpid());
    for (int i = 0; i < 20; i++) {
        v = _mm256_add_epi32(v, _mm256_set1_epi32(i * 77 + 1));
        struct timespec now;
        syscall(SYS_clock_gettime, CLOCK_REALTIME, &now);
        v = _mm256_xor_si256(v, _mm256_set1_epi64x(now.tv_nsec));
        unsigned long b[4];
        _mm256_storeu_si256((void *)b, v);
        place(b[0] + b[3]);
    }
    signal(SIGUSR2, spoils);                                        // the handler leaves something in a register, and the kernel takes it back
    long gave, who = getpid();
    unsigned long b[4] = {known, 2, 3, known};
    __asm__ volatile("vmovdqu (%2), %%ymm9\n\tsyscall\n\tvmovdqu %%ymm9, (%2)" : "=a"(gave) : "0"((long)SYS_kill), "r"(b), "D"(who), "S"((long)SIGUSR2) : "rcx", "r11", "memory", "xmm9");
    place(gave + b[0] + b[3]);
}
static void sorting(void)
{
    unsigned *all = malloc(20000 * sizeof *all);
    srandom(time(0));
    for (int i = 0; i < 20000; i++)
        all[i] = random();
    for (int gap = 9841; gap; gap /= 3) {
        for (int i = gap; i < 20000; i++) {
            unsigned x = all[i];
            int j = i;
            for (; j >= gap && all[j - gap] > x; j -= gap)
                all[j] = all[j - gap];
            all[j] = x;
        }
        bytes(all, 20000 * sizeof *all);
    }
    for (int i = 0; i < 12; i++)
        place(all[i * 1000]);
    free(all);
}

static const struct { const char *name; void (*way)(void); } WAYS[] = {
    {"clocks", clocks}, {"ticking", ticking}, {"chance", chance}, {"memory", memory}, {"files", files}, {"children", children}, {"sockets", sockets},
    {"waiting", waiting}, {"alarms", alarms}, {"seldom", seldom}, {"computing", computing}, {"faults", faults}, {"wanted", wanted}, {"wide", wide}, {"sorting", sorting},
};
int main(int argc, char **argv)
{
    for (unsigned i = 0; i < sizeof WAYS / sizeof *WAYS; i++)
        if (argc < 2 || !strcmp(argv[1], WAYS[i].name))
            WAYS[i].way();
    printf("%lx %d\n", known, places);
    return 0;
}
