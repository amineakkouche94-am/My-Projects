/* main.c -- Section 3 demo loop. On a board: LEDs rotate, all on while B1 is pressed.
 * In this repository it is executed by tests/test_sec3_gpio_model.py on Unicorn with a software model of
 * the RCC and GPIO registers (QEMU 8.2 does not model STM32F4 GPIO). STEPS limits the loop for the test. */
#include "stm32f4xx.h"
#include "gpio_led.h"

#ifndef STEPS
#define STEPS 0           /* 0 = forever */
#endif

static void delay(volatile uint32_t n) { while (n--) { } }

volatile uint32_t demo_done;

int main(void)
{
    gpio_init();
    uint32_t idx = 0;
#if STEPS == 0
    for (;;) {
        idx = led_step(idx, button_pressed());
        delay(400000u);                              /* ~0.25 s per step at 16 MHz (-O1) */
    }
#else
    for (uint32_t i = 0; i < STEPS; i++) {
        idx = led_step(idx, button_pressed());
        delay(10u);
    }
#endif
    demo_done = 1u;
    for (;;) { }
}
