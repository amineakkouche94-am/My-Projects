/* main.c -- Section 2 test runner: calls every assembly exercise with expected values computed in C,
 * prints PASS/FAIL lines through semihosting and exits with the number of failures. */
#include <stdint.h>
#include "lab2.h"
#include "semihost.h"

#define N_FLAG 0x80000000u
#define Z_FLAG 0x40000000u
#define C_FLAG 0x20000000u
#define V_FLAG 0x10000000u
#define NZCV(x) ((x) & 0xF0000000u)

static int fails, checks;
static void check(const char *name, uint32_t got, uint32_t exp)
{
    checks++;
    if (got != exp) { fails++; sh_puts("FAIL "); sh_puts(name); sh_put_u32(" got ", got); sh_put_u32("     exp ", exp); }
}

static uint8_t scratch[8] __attribute__((aligned(4)));
static const uint32_t arr[6] = {1, 2, 3, 400, 50000, 0x10000000};

int main(void)
{
    uint32_t o[8];
    lab_loads(o);
    check("movs imm8", o[0], 0x7F); check("modified imm", o[1], 0x00FF00FF); check("movw", o[2], 0xBEEF);
    check("movw+movt", o[3], 0xDEADBEEF); check("literal pool", o[4], 0x12345678); check("mvn", o[5], 0xFFFFFFFF);

    lab_endian(o, scratch);
    check("ldrb [0]", o[0], 0x44); check("ldrb [3]", o[1], 0x11); check("ldrh [0]", o[2], 0x3344);
    check("ldrh [2]", o[3], 0x1122); check("ldrsh", o[4], 0xFFFF8001); check("ldrsb", o[5], 0xFFFFFF80);
    check("ldr word", o[6], 0x11223344); check("memory byte 0", scratch[0], 0x44);

    uint32_t s = 0; for (int i = 0; i < 6; i++) s += arr[i];
    check("sum post-indexed", lab_sum_post(arr, 6), s); check("sum pre-indexed", lab_sum_pre(arr, 6), s);
    check("sum n=0", lab_sum_post(arr, 0), 0); check("offset #8", lab_offset_third(arr), 3);

    check("adds 1+1", NZCV(lab_flags_add(1, 1)), 0);
    check("adds FFFFFFFF+1", NZCV(lab_flags_add(0xFFFFFFFFu, 1)), Z_FLAG | C_FLAG);
    check("adds 7FFFFFFF+1", NZCV(lab_flags_add(0x7FFFFFFFu, 1)), N_FLAG | V_FLAG);
    check("adds 80000000+80000000", NZCV(lab_flags_add(0x80000000u, 0x80000000u)), Z_FLAG | C_FLAG | V_FLAG);
    check("subs 5-3", NZCV(lab_flags_sub(5, 3)), C_FLAG);
    check("subs 3-5", NZCV(lab_flags_sub(3, 5)), N_FLAG);
    check("subs 5-5", NZCV(lab_flags_sub(5, 5)), Z_FLAG | C_FLAG);
    check("subs 80000000-1", NZCV(lab_flags_sub(0x80000000u, 1)), C_FLAG | V_FLAG);

    check("max(-5,3)", (uint32_t)lab_max(-5, 3), 3); check("max(7,-9)", (uint32_t)lab_max(7, -9), 7);
    check("umax(0xFFFFFFFF,1)", lab_umax(0xFFFFFFFFu, 1), 0xFFFFFFFFu);
    check("max signed vs unsigned", (uint32_t)lab_max(-1, 1), 1);
    check("abs(-42)", (uint32_t)lab_abs(-42), 42); check("abs(17)", (uint32_t)lab_abs(17), 17);
    check("clamp(-3)", lab_clamp_u8(-3), 0); check("clamp(300)", lab_clamp_u8(300), 255); check("clamp(77)", lab_clamp_u8(77), 77);

    check("leaf(9)", lab_leaf(9), 82); check("nonleaf(3)", lab_nonleaf(3), 10 + 17);
    check("nested(3)", lab_nested(3), 2 * 27);
    check("fact(10)", lab_fact(10), 3628800); check("fact(0)", lab_fact(0), 1);
    check("stack used fact(5)", lab_stack_used(5), 5 * 8);
    check("LR after BL", lab_call_get_lr(), ((uint32_t)lab_after_bl) | 1u);

#ifdef FORCE_FAIL
    check("forced failure (test of the test)", 0, 1);
#endif
    sh_put_u32("checks ", (uint32_t)checks);
    sh_put_u32("failures ", (uint32_t)fails);
    sh_puts(fails ? "SEC2_RESULT FAIL\n" : "SEC2_RESULT PASS\n");
    sh_exit(fails);
}
