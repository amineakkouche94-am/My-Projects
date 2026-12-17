#ifndef GPIO_LED_H
#define GPIO_LED_H
#include <stdint.h>
/* STM32F407G-DISC1 user LEDs: PD12 green, PD13 orange, PD14 red, PD15 blue; user button B1 on PA0 */
#define LED_FIRST_PIN 12u
#define LED_MASK      (0xFu << LED_FIRST_PIN)
void gpio_init(void);
uint32_t button_pressed(void);
/* one step of the demo: button pressed -> all LEDs on; otherwise one LED on, rotating.
 * Returns the new rotation index (0..3). Uses BSRR so the update is atomic. */
uint32_t led_step(uint32_t idx, uint32_t pressed);
#endif
