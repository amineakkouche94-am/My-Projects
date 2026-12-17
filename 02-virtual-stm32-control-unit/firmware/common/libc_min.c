/* libc_min.c -- memcpy / memset / memmove for the freestanding firmware images (no C library linked).
 * GCC may emit calls to these for structure copies and initialisation. The loops are byte-wise and
 * the optimisation that turns such loops back into library calls is disabled for this file. */
#include <stddef.h>

void *memcpy(void *dst, const void *src, size_t n) __attribute__((optimize("no-tree-loop-distribute-patterns")));
void *memset(void *dst, int c, size_t n) __attribute__((optimize("no-tree-loop-distribute-patterns")));
void *memmove(void *dst, const void *src, size_t n) __attribute__((optimize("no-tree-loop-distribute-patterns")));

void *memcpy(void *dst, const void *src, size_t n)
{
    unsigned char *d = dst;
    const unsigned char *s = src;
    while (n-- > 0u) {
        *d++ = *s++;
    }
    return dst;
}

void *memset(void *dst, int c, size_t n)
{
    unsigned char *d = dst;
    while (n-- > 0u) {
        *d++ = (unsigned char)c;
    }
    return dst;
}

void *memmove(void *dst, const void *src, size_t n)
{
    unsigned char *d = dst;
    const unsigned char *s = src;
    if (d < s) {
        while (n-- > 0u) {
            *d++ = *s++;
        }
    } else {
        while (n-- > 0u) {
            d[n] = s[n];
        }
    }
    return dst;
}
