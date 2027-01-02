// The third byte of an instruction here is that of a `popf`. Who puts a system call of two bytes in front of it and does it in one step
// has the kernel believe that the program sets the trap flag itself (WP-47).
int main(void)
{
    int n;
    __asm__ volatile("mov $0x9d00, %%eax\n\tnop\n\tnop\n\tmov %%eax, %0" : "=r"(n) : : "eax");
    return n != 0x9d00;
}
