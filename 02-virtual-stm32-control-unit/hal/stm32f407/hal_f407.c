/* hal_f407.c -- HAL for an STM32F407VG board (pin map for the STM32F4-Discovery layout).
 *
 * Built by `make fw` (tcu_f407.elf). Register settings follow RM0090; the board bring-up procedure
 * is in docs/hardware-bring-up.md.
 *
 *   PA1  ADC1_IN1   temperature sensor output (0.5 V + 10 mV/degC, 0..1.75 V for -50..125 degC)
 *   PB4  TIM3_CH1   heater MOSFET gate driver input, AF2, 1 kHz PWM, active high
 *   PA2  USART2_TX  telemetry, AF7, 115200 8N1 (3.3 V logic: external USB-UART adapter)
 *   PA3  USART2_RX  commands,  AF7
 *   PD12 green LED  RUN        PD13 orange LED WARNING      PD14 red LED FAULT      PD15 blue LED IDLE
 * Clock: 16 MHz HSI, no PLL. ADC clock PCLK2/2 = 8 MHz, 480-cycle sampling (61.5 us per conversion).
 * Watchdog: IWDG, LSI ~32 kHz, prescaler 32, reload 500 -> about 0.5 s; refreshed from the control
 * path (hal_pwm_set), so a stalled control task resets the MCU. After reset PB4 is a floating input:
 * the gate driver needs a pull-down so that the heater is off during reset (hardware requirement). */
#include "hal.h"

#include "stm32f4_periph.h"
#include "stm32f4xx.h"

#define ADC_TIMEOUT_POLLS 2000u /* about 60 us conversion: generous bound before reporting not fresh */
#define LED_PINS          ((1u << 12) | (1u << 13) | (1u << 14) | (1u << 15))

static void gpio_af(GPIO_TypeDef *port, uint32_t pin, uint32_t af)
{
    port->MODER = (port->MODER & ~(3u << (2u * pin))) | (2u << (2u * pin));
    port->AFR[pin / 8u] = (port->AFR[pin / 8u] & ~(0xFu << (4u * (pin % 8u)))) | (af << (4u * (pin % 8u)));
}

static void adc1_init(void)
{
    RCC->APB2ENR |= RCC_APB2ENR_ADC1EN;
    (void)RCC->APB2ENR;
    GPIOA->MODER |= (3u << (2u * 1u));                           /* PA1 analogue */
    ADC123_COMMON->CCR = (ADC123_COMMON->CCR & ~ADC_CCR_ADCPRE); /* PCLK2 / 2 */
    ADC1->CR1 = 0u;                                              /* 12-bit, no scan */
    ADC1->CR2 = 0u;                                              /* single conversion, right aligned */
    ADC1->SMPR2 = (7u << ADC_SMPR2_SMP1_Pos);                    /* channel 1: 480 cycles */
    ADC1->SQR1 = 0u;                                             /* one conversion */
    ADC1->SQR3 = 1u;                                             /* channel 1 first */
    ADC1->CR2 = ADC_CR2_ADON;
}

static void iwdg_init(void)
{
    IWDG->KR = 0x5555u; /* unlock PR and RLR */
    IWDG->PR = 3u;      /* /32 */
    IWDG->RLR = 500u;
    IWDG->KR = 0xCCCCu; /* start (LSI starts automatically) */
}

void hal_init(void)
{
    RCC->AHB1ENR |= RCC_AHB1ENR_GPIOAEN | RCC_AHB1ENR_GPIOBEN | RCC_AHB1ENR_GPIODEN;
    (void)RCC->AHB1ENR;
    gpio_af(GPIOA, 2u, 7u);
    gpio_af(GPIOA, 3u, 7u);
    gpio_af(GPIOB, 4u, 2u);
    GPIOD->MODER = (GPIOD->MODER & ~0xFF000000u) | 0x55000000u; /* PD12..15 outputs */
    GPIOD->BSRR = LED_PINS << 16;                               /* all off */
    usart2_init(PERIPH_HSI_HZ, 115200u);
    tim3_pwm_init(PERIPH_HSI_HZ, HAL_PWM_STEPS);
    adc1_init();
    iwdg_init();
    systick_start(SystemCoreClock, 1000u / HAL_TICK_MS);
}

uint32_t hal_wait_tick(void)
{
    return systick_wait();
}

bool hal_adc_sample(uint16_t *raw)
{
    ADC1->CR2 |= ADC_CR2_SWSTART;
    for (uint32_t i = 0u; i < ADC_TIMEOUT_POLLS; i++) {
        if ((ADC1->SR & ADC_SR_EOC) != 0u) {
            *raw = (uint16_t)(ADC1->DR & 0x0FFFu); /* reading DR clears EOC */
            return true;
        }
    }
    return false; /* reported to the core as a missing sample (stale counter) */
}

void hal_pwm_set(float duty)
{
    const float d = tcu_clampf(duty, 0.0f, 1.0f);
    tim3_pwm_set_counts((uint32_t)(d * (float)HAL_PWM_STEPS + 0.5f));
    IWDG->KR = 0xAAAAu; /* refresh: the control task ran */
}

void hal_uart_write(const char *s, size_t n)
{
    usart2_write(s, n);
}

int hal_uart_getc(void)
{
    return usart2_getc();
}

void hal_status_indicator(tcu_state_t state)
{
    uint32_t on = 0u;
    switch (state) {
    case TCU_STATE_RUN:
        on = 1u << 12;
        break;
    case TCU_STATE_WARNING:
        on = 1u << 13;
        break;
    case TCU_STATE_FAULT:
        on = 1u << 14;
        break;
    case TCU_STATE_IDLE:
        on = 1u << 15;
        break;
    case TCU_STATE_INIT:
    default:
        on = 0u;
        break;
    }
    GPIOD->BSRR = on | ((LED_PINS & ~on) << 16);
}

bool hal_should_stop(void)
{
    return false;
}

/* Safe state on processor faults: heater off, red LED on, wait for the watchdog reset. */
void HardFault_Handler(void);
void HardFault_Handler(void)
{
    tim3_pwm_force_off();
    GPIOD->BSRR = (1u << 14) | ((LED_PINS & ~(1u << 14)) << 16);
    for (;;) {
    }
}
