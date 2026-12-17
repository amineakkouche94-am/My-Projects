/* stm32f4_periph.c -- USART2, TIM3 PWM and SysTick drivers (CMSIS device header, no ST HAL). */
#include "stm32f4_periph.h"

#include "stm32f4xx.h"

/* ---- USART2 ------------------------------------------------------------------------------------ */
static uint32_t g_usart_overruns;

uint32_t usart2_brr(uint32_t pclk_hz, uint32_t baud)
{
    /* OVER8 = 0: USARTDIV = f / (16 * baud); BRR = 16 * USARTDIV = f / baud (mantissa:fraction). */
    return (pclk_hz + baud / 2u) / baud;
}

void usart2_init(uint32_t pclk_hz, uint32_t baud)
{
    RCC->APB1ENR |= RCC_APB1ENR_USART2EN;
    (void)RCC->APB1ENR; /* read back: delay after enabling the clock (RM0090 errata note) */
    USART2->CR1 = 0u;
    USART2->BRR = usart2_brr(pclk_hz, baud); /* 16 MHz, 115200 -> 0x8B, -0.08 % */
    USART2->CR2 = 0u;                        /* 1 stop bit */
    USART2->CR3 = 0u;
    USART2->CR1 = USART_CR1_UE | USART_CR1_TE | USART_CR1_RE; /* 8 data bits, no parity */
}

void usart2_write(const char *s, size_t n)
{
    for (size_t i = 0u; i < n; i++) {
        while ((USART2->SR & USART_SR_TXE) == 0u) {
        }
        USART2->DR = (uint8_t)s[i];
    }
}

int usart2_getc(void)
{
    const uint32_t sr = USART2->SR;
    if ((sr & USART_SR_ORE) != 0u) {
        g_usart_overruns++; /* SR then DR read clears ORE */
    }
    if ((sr & (USART_SR_RXNE | USART_SR_ORE)) == 0u) {
        return -1;
    }
    return (int)(USART2->DR & 0xFFu);
}

uint32_t usart2_overruns(void)
{
    return g_usart_overruns;
}

/* ---- TIM3 CH1 PWM ------------------------------------------------------------------------------ */
void tim3_pwm_init(uint32_t tim_clk_hz, uint32_t steps)
{
    RCC->APB1ENR |= RCC_APB1ENR_TIM3EN;
    (void)RCC->APB1ENR;
    TIM3->CR1 = 0u;
    TIM3->PSC = tim_clk_hz / 1000000u - 1u;                     /* 1 MHz counter clock          */
    TIM3->ARR = steps - 1u;                                     /* 1000 counts -> 1 kHz PWM     */
    TIM3->CCR1 = 0u;                                            /* start with the heater off    */
    TIM3->CCMR1 = (6u << TIM_CCMR1_OC1M_Pos) | TIM_CCMR1_OC1PE; /* PWM mode 1, preload        */
    TIM3->CCER = TIM_CCER_CC1E;                                 /* active high                  */
    TIM3->EGR = TIM_EGR_UG;                                     /* load PSC/ARR/CCR1 now        */
    TIM3->CR1 = TIM_CR1_ARPE | TIM_CR1_CEN;
}

void tim3_pwm_set_counts(uint32_t ccr)
{
    TIM3->CCR1 = ccr; /* takes effect at the next update event (preload) */
}

uint32_t tim3_pwm_get_counts(void)
{
    return TIM3->CCR1;
}

uint32_t tim3_pwm_period_counts(void)
{
    return TIM3->ARR + 1u;
}

void tim3_pwm_force_off(void)
{
    TIM3->CCR1 = 0u;
    TIM3->CCER &= ~TIM_CCER_CC1E;
}

/* ---- SysTick ----------------------------------------------------------------------------------- */
static volatile uint32_t g_ticks;
static uint32_t g_last;

void SysTick_Handler(void);
void SysTick_Handler(void)
{
    g_ticks++;
}

void systick_start(uint32_t core_hz, uint32_t tick_hz)
{
    g_ticks = 0u;
    g_last = 0u;
    (void)SysTick_Config(core_hz / tick_hz); /* processor clock, interrupt enabled */
}

uint32_t systick_wait(void)
{
    uint32_t now;
    for (;;) {
        __disable_irq(); /* close the window between the test and WFI */
        now = g_ticks;
        if (now != g_last) {
            __enable_irq();
            break;
        }
        __WFI(); /* a pending interrupt wakes the core even with PRIMASK set */
        __enable_irq();
    }
    const uint32_t elapsed = now - g_last;
    g_last = now;
    return elapsed;
}

uint32_t systick_count(void)
{
    return g_ticks;
}
