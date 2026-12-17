/*
 * hal.h -- hardware abstraction used by the application layer (app.c).
 *
 * Three implementations exist, selected at link time:
 *   hal/host/hal_host.c         Linux process; virtual world in software (unit tests, host simulation)
 *   hal/qemu_f405/hal_qemu.c    QEMU netduinoplus2 (STM32F405 model): real USART2/TIM3/SysTick registers,
 *                               virtual world in place of the analogue front end (QEMU has no usable ADC)
 *   hal/stm32f407/hal_f407.c    STM32F407VG: ADC1, TIM3 PWM, USART2, GPIO LEDs. Board image
 *                               (tcu_f407.elf), STM32F4-Discovery pin map.
 */
#ifndef HAL_H
#define HAL_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "tcu.h"

#define HAL_TICK_MS 10u /* scheduler tick */

void hal_init(void);
/* Block until the next tick. Returns the number of ticks elapsed since the previous return
 * (1 when the application kept up; more than 1 means ticks were missed = overrun). */
uint32_t hal_wait_tick(void);
/* Read the temperature channel. Returns true when *raw holds a new conversion. */
bool hal_adc_sample(uint16_t *raw);
/* Heater PWM: duty is clamped to [0, 1] and quantised to 1/HAL_PWM_STEPS. */
#define HAL_PWM_STEPS 1000u
void hal_pwm_set(float duty);
void hal_uart_write(const char *s, size_t n);
int hal_uart_getc(void); /* next received byte, or -1 */
void hal_status_indicator(tcu_state_t state);
bool hal_should_stop(void); /* end of an emulated scenario; always false on hardware */

#endif /* HAL_H */
