/* hal_host.c -- HAL for a Linux process: the virtual world replaces the hardware, frames go to stdout.
 * Tick = one call of hal_wait_tick(); there is no wall-clock pacing (the simulation runs as fast as
 * possible). The PWM register is emulated with the same 1/1000 quantisation as TIM3 on the target. */
#include <stdio.h>

#include "hal.h"
#include "hal_host.h"

static vworld_t *g_world;
static uint32_t g_ccr; /* emulated TIM3->CCR1, ARR + 1 = HAL_PWM_STEPS */
static FILE *g_out;

void hal_host_attach(vworld_t *world, FILE *out)
{
    g_world = world;
    g_out = out;
}

uint32_t hal_host_pwm_counts(void)
{
    return g_ccr;
}

void hal_init(void)
{
    g_ccr = 0u;
}

uint32_t hal_wait_tick(void)
{
    vworld_advance(g_world, HAL_TICK_MS, (float)g_ccr / (float)HAL_PWM_STEPS);
    return 1u;
}

bool hal_adc_sample(uint16_t *raw)
{
    return vworld_sample(g_world, raw);
}

void hal_pwm_set(float duty)
{
    const float d = tcu_clampf(duty, 0.0f, 1.0f);
    g_ccr = (uint32_t)(d * (float)HAL_PWM_STEPS + 0.5f);
}

void hal_uart_write(const char *s, size_t n)
{
    if (g_out != NULL) {
        (void)fwrite(s, 1u, n, g_out);
    }
}

int hal_uart_getc(void)
{
    return vworld_getc(g_world);
}

void hal_status_indicator(tcu_state_t state)
{
    (void)state;
}

bool hal_should_stop(void)
{
    return vworld_done(g_world);
}
