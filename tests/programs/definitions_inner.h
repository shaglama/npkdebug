#ifdef FROM_OUTER
#define TAIL outer
#else
#define TAIL direct
#endif
#define THERE 2
int NAMED(TAIL)(void) { return THERE; }
#define PASSING 1
#undef PASSING
#define INNER_LATE 3
