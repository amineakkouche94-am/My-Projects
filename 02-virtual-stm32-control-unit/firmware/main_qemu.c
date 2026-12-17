/* main_qemu.c -- entry point of the QEMU image (netduinoplus2, STM32F405 model).
 * The scenario name is taken from the semihosting command line (QEMU option
 * -semihosting-config enable=on,target=native,arg=tcu,arg=<scenario>); default "nominal".
 * UART frames go to USART2 (QEMU's second serial port). At the end, one SUMMARY line is written
 * through semihosting (stderr of QEMU) and the image exits with code 0, 2 (bad scenario) or 3 (bad config). */
#include <stdint.h>

#include "app.h"
#include "hal.h"
#include "hal_qemu.h"
#include "semihost.h"
#include "stm32f4_periph.h"
#include "stm32f4xx.h"
#include "vworld.h"

extern uint32_t __stack_limit[];
extern uint32_t __initial_sp[];

#define STACK_PATTERN 0xA5A5A5A5u

static vworld_t g_world;
static app_t g_app;

/* Fill the unused part of the main stack with a pattern (high-water mark measurement). */
static void stack_paint(void)
{
    uint32_t *p = __stack_limit;
    const uint32_t *sp = (const uint32_t *)__get_MSP();
    while (p < sp - 16) { /* keep 64 bytes below the current frame */
        *p++ = STACK_PATTERN;
    }
}

static uint32_t stack_used_bytes(void)
{
    const uint32_t *p = __stack_limit;
    while (p < __initial_sp && *p == STACK_PATTERN) {
        p++;
    }
    return (uint32_t)((uintptr_t)__initial_sp - (uintptr_t)p);
}

static void sh_kv(const char *key, uint32_t value)
{
    char num[12];
    (void)tcu_format_u32(num, sizeof num, value);
    sh_puts(" ");
    sh_puts(key);
    sh_puts("=");
    sh_puts(num);
}

/* Last space-separated word of the command line, or "nominal". */
static const char *scenario_from_cmdline(char *buf, int len)
{
    if (sh_get_cmdline(buf, len) != 0) {
        return "nominal";
    }
    const char *word = buf;
    for (const char *p = buf; *p != '\0'; p++) {
        if (*p == ' ' && p[1] != '\0') {
            word = p + 1;
        }
    }
    return (*word != '\0') ? word : "nominal";
}

int main(void)
{
    stack_paint();
    static char cmdline[96];
    const char *name = scenario_from_cmdline(cmdline, (int)sizeof cmdline);
    const vw_scenario_t *sc = vworld_find_scenario(name);
    if (sc == 0) {
        sh_puts("unknown scenario\n");
        sh_exit(2);
    }
    vw_params_t params;
    vworld_default_params(&params);
    vworld_init(&g_world, &params, sc);
    hal_qemu_attach(&g_world);

    tcu_config_t cfg;
    tcu_config_default(&cfg);
    if (tcu_config_validate(&cfg) != 0u) {
        sh_puts("invalid configuration\n");
        sh_exit(3);
    }
    hal_init();
    app_init(&g_app, &cfg);
    app_boot(&g_app, sc->name);
    app_run(&g_app);

    hal_pwm_set(0.0f);
    sh_puts("SUMMARY scenario=");
    sh_puts(sc->name);
    sh_kv("ticks", g_app.stats.ticks);
    sh_kv("overruns", g_app.stats.overruns);
    sh_kv("steps", g_app.stats.control_steps);
    sh_kv("frames", g_app.stats.frames_tx);
    sh_kv("dropped", g_app.stats.frames_dropped);
    sh_kv("cmd_rx", g_app.stats.cmd_rx);
    sh_kv("cmd_bad", g_app.stats.cmd_bad);
    sh_kv("busy", g_app.stats.cmd_busy);
    sh_kv("uart_overruns", usart2_overruns());
    sh_kv("stack_used", stack_used_bytes());
    sh_kv("stack_size", (uint32_t)((uintptr_t)__initial_sp - (uintptr_t)__stack_limit));
    sh_kv("temp_max_cC", (uint32_t)(g_world.temp_max_c * 100.0f + 0.5f));
    sh_puts("\n");
    sh_exit(0);
}
