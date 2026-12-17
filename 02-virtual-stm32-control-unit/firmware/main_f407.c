/* main_f407.c -- entry point of the STM32F407VG board image.
 * Same application and core as the QEMU image; the board HAL reads ADC1 and drives TIM3/LEDs, and
 * commands arrive on USART2 only (no scripted operator, no virtual world). */
#include "app.h"
#include "hal.h"

static app_t g_app;

int main(void)
{
    tcu_config_t cfg;
    tcu_config_default(&cfg);
    hal_init();
    app_init(&g_app, &cfg);
    app_boot(&g_app, "stm32f407");
    for (;;) {
        app_tick(&g_app, hal_wait_tick());
    }
}
