/* semihost.c -- (from P6) SYS_WRITE0 (0x04), SYS_GET_CMDLINE (0x15) and SYS_EXIT_EXTENDED (0x20). */
#include "semihost.h"

static int sh_call(int op, const void *arg)
{
    register int r0 __asm__("r0") = op;
    register const void *r1 __asm__("r1") = arg;
    __asm__ volatile("bkpt 0xAB" : "+r"(r0) : "r"(r1) : "memory");
    return r0;
}

void sh_puts(const char *s) { sh_call(0x04, s); }

void sh_put_u32(const char *label, uint32_t v)
{
    char buf[16];
    static const char hex[] = "0123456789ABCDEF";
    sh_puts(label);
    buf[0] = '0'; buf[1] = 'x';
    for (int i = 0; i < 8; i++) buf[2 + i] = hex[(v >> (28 - 4 * i)) & 0xF];
    buf[10] = '\n'; buf[11] = 0;
    sh_puts(buf);
}

int sh_get_cmdline(char *buf, int len)
{
    struct {
        char *buf;
        int len;
    } block = {buf, len};
    return sh_call(0x15, &block);
}

void sh_exit(int code)
{
    uint32_t block[2] = {0x20026u /* ADP_Stopped_ApplicationExit */, (uint32_t)code};
    sh_call(0x20, block);
    for (;;) { }
}
