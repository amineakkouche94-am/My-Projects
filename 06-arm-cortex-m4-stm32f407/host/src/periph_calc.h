/* periph_calc.h -- portable calculations behind the timer, USART and ADC exercises (RM0090).
 * Pure functions: unit-tested on the host (host/tests) and linked into the QEMU firmware. */
#ifndef PERIPH_CALC_H
#define PERIPH_CALC_H
#include <stdint.h>

/* Timer time base: f_update = f_tim / ((PSC+1)(ARR+1)). Chooses the smallest PSC with ARR <= arr_max.
 * Returns 0 when the division is exact, 1 when approximated (closest ARR), -1 if impossible. */
int timer_timebase(uint32_t f_tim, uint32_t f_update, uint32_t arr_max, uint32_t *psc, uint32_t *arr);
/* PWM mode 1: compare value for a duty cycle in per-mille of the period (ARR+1 counts). */
uint32_t timer_pwm_ccr(uint32_t arr, uint32_t duty_permille);
/* USART BRR for oversampling by 16 (over8 = 0) or 8 (over8 = 1); error in parts per million. */
uint32_t usart_brr(uint32_t f_pclk, uint32_t baud, int over8, int32_t *err_ppm);
/* Time of one UART frame in nanoseconds (start + data + parity + stop bits). */
uint32_t uart_frame_ns(uint32_t baud, uint32_t data_bits, uint32_t parity_bits, uint32_t stop_bits);
/* ADC conversion time in nanoseconds: (sampling cycles + resolution bits) / f_adcclk. */
uint32_t adc_conv_ns(uint32_t f_adcclk, uint32_t sample_cycles, uint32_t resolution_bits);
/* CPU events to receive n bytes: 0 = polling (n busy-wait loops), 1 = one interrupt per byte,
 * 2 = DMA with half- and transfer-complete interrupts. Returns the number of CPU interrupts or polls. */
uint32_t uart_rx_cpu_events(uint32_t n_bytes, int method);
#endif
