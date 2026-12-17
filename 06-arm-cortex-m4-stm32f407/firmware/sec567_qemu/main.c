/* main.c -- Sections 5-7 on the QEMU "netduinoplus2" machine (STM32F405 SoC model, Cortex-M4F).
 * Exercises only peripherals that QEMU 8.2 models for this SoC: USART2 (polling TX), the core SysTick
 * timer, TIM2 update interrupt through the NVIC, NVIC pending/enable and PRIMASK behaviour.
 * RCC is not modelled by QEMU (writes ignored), so the clock-enable writes are kept for correctness on
 * real silicon but have no effect in the emulator. Output: USART2 text + semihosting exit code. */
#include "stm32f4xx.h"
#include "periph_calc.h"
#include "semihost.h"

static volatile uint32_t systick_count, tim2_count, exti0_count;
static int fails;

void SysTick_Handler(void) { systick_count++; }
void TIM2_IRQHandler(void)
{
    if (TIM2->SR & TIM_SR_UIF) { TIM2->SR = ~TIM_SR_UIF; tim2_count++; }   /* rc_w0: write 0 to clear */
}
void EXTI0_IRQHandler(void) { exti0_count++; }

static void uart_putc(char c)
{
    while (!(USART2->SR & USART_SR_TXE)) { }                    /* polling: wait for an empty data register */
    USART2->DR = (uint8_t)c;
}
static void uart_puts(const char *s) { while (*s) uart_putc(*s++); }
static void uart_put_dec(const char *label, uint32_t v)
{
    char b[11]; int i = 10; b[i] = 0;
    do { b[--i] = (char)('0' + v % 10u); v /= 10u; } while (v && i);
    uart_puts(label); uart_puts(&b[i]); uart_puts("\r\n");
}
static void expect(const char *what, int ok) { uart_puts(ok ? "PASS " : "FAIL "); uart_puts(what); uart_puts("\r\n"); if (!ok) fails++; }

int main(void)
{
    /* --- Section 6: USART2, 115200 8N1 from a 16 MHz APB1 clock (HSI) --- */
    RCC->APB1ENR |= RCC_APB1ENR_USART2EN | RCC_APB1ENR_TIM2EN;
    int32_t ppm;
    USART2->BRR = usart_brr(SystemCoreClock, 115200u, 0, &ppm);   /* 0x8B */
    USART2->CR1 = USART_CR1_UE | USART_CR1_TE;
    uart_puts("SEC567 start (QEMU netduinoplus2 / STM32F405 model)\r\n");
    uart_put_dec("BRR=", USART2->BRR);

    /* --- Section 7a: NVIC pending vs. enabled --- */
    NVIC_SetPendingIRQ(EXTI0_IRQn);                               /* pend without enabling */
    for (volatile int i = 0; i < 100; i++) { }
    expect("pending IRQ not taken while disabled in NVIC", exti0_count == 0u && NVIC_GetPendingIRQ(EXTI0_IRQn) == 1u);
    __disable_irq();                                              /* PRIMASK = 1 */
    NVIC_EnableIRQ(EXTI0_IRQn);
    for (volatile int i = 0; i < 100; i++) { }
    expect("enabled IRQ masked by PRIMASK", exti0_count == 0u);
    __enable_irq();                                               /* PRIMASK = 0: taken now */
    __ISB();
    expect("IRQ taken after PRIMASK cleared, pending bit cleared", exti0_count == 1u && NVIC_GetPendingIRQ(EXTI0_IRQn) == 0u);

    /* --- Section 7b: SysTick exception every 1 ms of core clock --- */
    expect("SysTick_Config accepted", SysTick_Config(SystemCoreClock / 1000u) == 0u);
    while (systick_count < 10u) { __WFI(); }
    SysTick->CTRL = 0;
    uart_put_dec("systick_count=", systick_count);
    expect("SysTick handler ran 10 times", systick_count >= 10u);

    /* --- Section 5 + 7c: TIM2 time base, update interrupt through the NVIC --- */
    uint32_t psc, arr;
    expect("timer_timebase(16 MHz, 1 kHz)", timer_timebase(SystemCoreClock, 1000u, 0xFFFFFFFFu, &psc, &arr) == 0);
    TIM2->PSC = psc;
    TIM2->ARR = arr;
    TIM2->EGR = TIM_EGR_UG;                                       /* load PSC/ARR now */
    TIM2->SR = 0;
    TIM2->DIER = TIM_DIER_UIE;                                    /* peripheral-level enable */
    NVIC_SetPriority(TIM2_IRQn, 2);
    NVIC_EnableIRQ(TIM2_IRQn);                                    /* NVIC-level enable */
    TIM2->CR1 = TIM_CR1_CEN;
    uint32_t guard = 0;
    while (tim2_count < 5u && guard++ < 50000000u) { }
    TIM2->CR1 = 0;
    uart_put_dec("tim2_count=", tim2_count);
    uart_put_dec("TIM2_PSC=", TIM2->PSC);
    uart_put_dec("TIM2_ARR=", TIM2->ARR);
    expect("TIM2 update interrupt ran 5 times", tim2_count >= 5u);

    uart_puts(fails ? "SEC567_RESULT FAIL\r\n" : "SEC567_RESULT PASS\r\n");
    sh_exit(fails);
}
