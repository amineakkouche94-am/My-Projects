/* gpio_led.c -- Section 3: register-level GPIO with the CMSIS device header (RM0090 chapters 6 and 8).
 * Sequence: (1) enable the AHB1 clock of the port in RCC, (2) configure MODER/OTYPER/OSPEEDR/PUPDR,
 * (3) drive pins through BSRR (atomic set/reset) and read inputs through IDR. */
#include "stm32f4xx.h"
#include "gpio_led.h"

void gpio_init(void)
{
    RCC->AHB1ENR |= RCC_AHB1ENR_GPIOAEN | RCC_AHB1ENR_GPIODEN;   /* clocks first, else writes are ignored */
    (void)RCC->AHB1ENR;                                          /* read back: two-cycle delay after enable (RM0090 errata note) */

    uint32_t moder = GPIOD->MODER;
    moder &= ~(0xFFu << (2u * LED_FIRST_PIN));                   /* PD12..15: clear mode bits */
    moder |=  (0x55u << (2u * LED_FIRST_PIN));                   /* 01 = general-purpose output */
    GPIOD->MODER = moder;
    GPIOD->OTYPER &= ~LED_MASK;                                  /* push-pull */
    GPIOD->OSPEEDR &= ~(0xFFu << (2u * LED_FIRST_PIN));          /* low speed is enough for LEDs */
    GPIOD->PUPDR &= ~(0xFFu << (2u * LED_FIRST_PIN));            /* no pull resistor */

    GPIOA->MODER &= ~(3u << 0);                                  /* PA0 input (B1 has an external pull-down) */
    GPIOA->PUPDR &= ~(3u << 0);
    GPIOD->BSRR = LED_MASK << 16;                                /* all LEDs off */
}

uint32_t button_pressed(void) { return GPIOA->IDR & 1u; }

uint32_t led_step(uint32_t idx, uint32_t pressed)
{
    if (pressed) {
        GPIOD->BSRR = LED_MASK;                                  /* set PD12..15 */
        return idx;
    }
    uint32_t on = 1u << (LED_FIRST_PIN + idx);
    GPIOD->BSRR = ((LED_MASK & ~on) << 16) | on;                 /* reset the others, set one, atomically */
    return (idx + 1u) & 3u;
}
