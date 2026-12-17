/* Host unit tests for periph_calc (gcc -fsanitize=address,undefined). Expected values are computed by hand
 * from the RM0090 formulas (worked examples in docs/verification-plan.md). */
#include <stdio.h>
#include <stdlib.h>
#include "periph_calc.h"

static int fails, tests;
#define CHECK(cond) do { tests++; if (!(cond)) { fails++; printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #cond); } } while (0)

int main(void)
{
    uint32_t psc = 0, arr = 0; int32_t ppm = 0;
    /* timer: 16 MHz, 1 kHz -> PSC 0, ARR 15999 (exact) */
    CHECK(timer_timebase(16000000u, 1000u, 0xFFFFu, &psc, &arr) == 0 && psc == 0u && arr == 15999u);
    /* 16 MHz, 1 Hz with a 16-bit ARR -> (PSC+1)(ARR+1) = 16e6 with PSC+1 = 250 (first divisor >= 245) */
    CHECK(timer_timebase(16000000u, 1u, 0xFFFFu, &psc, &arr) == 0 && psc == 249u && arr == 63999u);
    /* 32-bit ARR (TIM2/TIM5): 1 Hz needs no prescaler */
    CHECK(timer_timebase(16000000u, 1u, 0xFFFFFFFFu, &psc, &arr) == 0 && psc == 0u && arr == 15999999u);
    /* 84 MHz timer clock, 7 Hz: 84e6 / 7 = 12e6 exactly, split over PSC and a 16-bit ARR */
    CHECK(timer_timebase(84000000u, 7u, 0xFFFFu, &psc, &arr) == 0);
    CHECK((uint64_t)(psc + 1u) * (arr + 1u) == 12000000u);
    CHECK(timer_timebase(16000000u, 3u, 0xFFFFu, &psc, &arr) == 1);   /* 16e6/3 not integer */
    CHECK(timer_timebase(16000000u, 0u, 0xFFFFu, &psc, &arr) == -1);
    CHECK(timer_timebase(1000u, 2000u, 0xFFFFu, &psc, &arr) == -1);
    /* PWM: ARR = 999 -> 25 % = 250, 0 % = 0, 100 % = ARR + 1 */
    CHECK(timer_pwm_ccr(999u, 250u) == 250u);
    CHECK(timer_pwm_ccr(999u, 0u) == 0u);
    CHECK(timer_pwm_ccr(999u, 1000u) == 1000u);
    /* USART: 16 MHz, 115200, OVER8 = 0 -> USARTDIV 8.6875 -> BRR 0x8B, error -0.08 % (RM0090 table) */
    CHECK(usart_brr(16000000u, 115200u, 0, &ppm) == 0x8Bu);
    CHECK(ppm > -800 && ppm < -750);
    /* 16 MHz, 9600 -> USARTDIV 104.1875 -> 0x683 */
    CHECK(usart_brr(16000000u, 9600u, 0, &ppm) == 0x683u);
    /* 42 MHz APB1, 115200 -> USARTDIV 22.8125 -> 0x16D */
    CHECK(usart_brr(42000000u, 115200u, 0, &ppm) == 0x16Du);
    /* OVER8 = 1, 16 MHz, 115200 -> USARTDIV 17.375 -> mantissa 17, fraction 3 -> 0x113 */
    CHECK(usart_brr(16000000u, 115200u, 1, &ppm) == 0x113u);
    /* frame: 8N1 at 115200 = 10 bits = 86806 ns */
    CHECK(uart_frame_ns(115200u, 8u, 0u, 1u) == 86806u);
    CHECK(uart_frame_ns(9600u, 8u, 1u, 2u) == 1250000u);
    /* ADC: 30 MHz, 3 cycles + 12 bits = 15 cycles = 500 ns (RM0090 example) */
    CHECK(adc_conv_ns(30000000u, 3u, 12u) == 500u);
    CHECK(adc_conv_ns(21000000u, 480u, 12u) == 23429u);
    /* CPU events for 100 bytes: polling 100, byte IRQ 100, DMA 2 */
    CHECK(uart_rx_cpu_events(100u, 0) == 100u && uart_rx_cpu_events(100u, 1) == 100u && uart_rx_cpu_events(100u, 2) == 2u);
    CHECK(uart_rx_cpu_events(1u, 2) == 1u && uart_rx_cpu_events(0u, 2) == 0u);

    printf("host tests: %d checks, %d failures\n", tests, fails);
    printf(fails ? "HOST_RESULT FAIL\n" : "HOST_RESULT PASS\n");
    return fails ? EXIT_FAILURE : EXIT_SUCCESS;
}
