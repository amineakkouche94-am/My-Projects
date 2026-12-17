/* semihost.h -- (from P6) minimal ARM semihosting (BKPT 0xAB) used to report results from QEMU.
 * On a real board without a debugger attached, BKPT would halt the core: these helpers are for
 * emulation runs only (define NO_SEMIHOSTING to compile them out). */
#ifndef SEMIHOST_H
#define SEMIHOST_H
#include <stdint.h>
void sh_puts(const char *s);
void sh_put_u32(const char *label, uint32_t v);
int sh_get_cmdline(char *buf, int len); /* SYS_GET_CMDLINE: 0 on success */
void sh_exit(int code) __attribute__((noreturn));
#endif
