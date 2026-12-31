// Values, texts and arguments that are longer than a screen is wide: where a line breaks, and how far in it goes on (WP-37).
struct pair { int first, second; const char *name; };
struct deep { struct pair one, two; int numbers[12]; double d; } g = {{1,2,"a name"},{3,4,"another name"},{1,2,3,4,5,6,7,8,9,10,11,12},2.5};
int many[40]; int same[30] = {7,7,7,7,7,7,7,7,7,7,7,7,1,2,2,2}; char text[] = "a long text that goes on and on and on, and doesn't end before the width of the screen is reached, and then some more of it"; char *words[] = {"alpha","beta","gamma","delta","epsilon","zeta","eta","theta","iota","kappa","lambda","mu"};
int callee_with_a_long_name(int first_argument, const char *second_argument, struct pair *third, double fourth_argument) { int local_one = 1, local_two = 2; return first_argument + local_one + local_two; }
unsigned long long lengths[4];
int main(int argc, char **argv) { for (int i = 0; i < 40; i++) many[i] = i * 1000; return callee_with_a_long_name(12345678, "the second argument", &g.one, 3.25); }
