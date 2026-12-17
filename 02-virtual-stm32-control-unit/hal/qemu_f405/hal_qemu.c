/* hal_qemu.c -- HAL for the QEMU "netduinoplus2" machine (STM32F405 SoC model, Cortex-M4F).
 *
 * Real (emulated) peripherals: USART2 transmit and receive, TIM3 registers, SysTick, NVIC, WFI.
 * Virtual: the analogue front end. QEMU 8.2 models the STM32F405 ADC as a free-running counter
 * that does not depend on any input, so the temperature sample comes from vworld (plant + sensor
 * model) instead. The heater power seen by the plant is read back from TIM3->CCR1 / (ARR + 1),
 * i.e. from the register the firmware wrote. GPIO is not modelled by QEMU 8.2 for this SoC, so
 * the status indicator is reported in the telemetry state field only. */
#include "hal.h"

#include "hal_qemu.h"
#include "stm32f4_periph.h"
#include "stm32f4xx.h"

static vworld_t *g_world;

void hal_qemu_attach(vworld_t *world)
{
    g_world = world;
}

void hal_init(void)
{
    usart2_init(PERIPH_HSI_HZ, 115200u);
    tim3_pwm_init(PERIPH_HSI_HZ, HAL_PWM_STEPS);
    systick_start(SystemCoreClock, 1000u / HAL_TICK_MS);
}

uint32_t hal_wait_tick(void)
{
    const uint32_t elapsed = systick_wait();
    const float duty = (float)tim3_pwm_get_counts() / (float)tim3_pwm_period_counts();
    for (uint32_t i = 0u; i < elapsed; i++) {
        vworld_advance(g_world, HAL_TICK_MS, duty);
    }
    return elapsed;
}

bool hal_adc_sample(uint16_t *raw)
{
    return vworld_sample(g_world, raw);
}

void hal_pwm_set(float duty)
{
    const float d = tcu_clampf(duty, 0.0f, 1.0f);
    tim3_pwm_set_counts((uint32_t)(d * (float)HAL_PWM_STEPS + 0.5f));
}

void hal_uart_write(const char *s, size_t n)
{
    usart2_write(s, n);
}

int hal_uart_getc(void)
{
    const int c = usart2_getc(); /* bytes typed on QEMU's serial port first */
    return (c >= 0) ? c : vworld_getc(g_world);
}

void hal_status_indicator(tcu_state_t state)
{
    (void)state;
}

bool hal_should_stop(void)
{
    return vworld_done(g_world);
}
