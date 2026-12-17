/*
 * stm32f4_periph.h -- register-level drivers shared by the STM32F405 (QEMU) and STM32F407 back ends.
 * Only peripherals whose addresses and register layouts are identical on both parts (RM0090) are used:
 * USART2, TIM3 and the Cortex-M4 SysTick. Clock: 16 MHz HSI after reset, no PLL (APB1 = 16 MHz).
 */
#ifndef STM32F4_PERIPH_H
#define STM32F4_PERIPH_H

#include <stddef.h>
#include <stdint.h>

#define PERIPH_HSI_HZ 16000000u

/* USART2, 8N1, polling transmit, polling receive (RXNE). */
void usart2_init(uint32_t pclk_hz, uint32_t baud);
uint32_t usart2_brr(uint32_t pclk_hz, uint32_t baud); /* oversampling by 16, rounded */
void usart2_write(const char *s, size_t n);
int usart2_getc(void); /* -1 when no byte is waiting; overrun is cleared and counted */
uint32_t usart2_overruns(void);

/* TIM3 channel 1, PWM mode 1, edge-aligned. Counter clock 1 MHz, period `steps` counts. */
void tim3_pwm_init(uint32_t tim_clk_hz, uint32_t steps);
void tim3_pwm_set_counts(uint32_t ccr);
uint32_t tim3_pwm_get_counts(void);
uint32_t tim3_pwm_period_counts(void);
void tim3_pwm_force_off(void); /* CCR1 = 0 and channel output disabled: used by fault handlers */

/* SysTick periodic interrupt and race-free wait (PRIMASK + WFI). */
void systick_start(uint32_t core_hz, uint32_t tick_hz);
uint32_t systick_wait(void); /* ticks elapsed since the previous return */
uint32_t systick_count(void);

#endif /* STM32F4_PERIPH_H */
