/* system_stm32f4_min.c -- minimal CMSIS system file (MIT, written for this repository; from P6).
 * After reset the STM32F405/F407 runs from the 16 MHz internal HSI oscillator; SystemCoreClock keeps that
 * value (the original STM32F407 lab measured SystemCoreClock = 16 MHz). No PLL configuration is done here. */
#include "stm32f4xx.h"

uint32_t SystemCoreClock = 16000000u; /* HSI */

void SystemInit(void)
{
    SCB->CPACR |= (3uL << 20) | (3uL << 22); /* CP10, CP11 full access: enable the FPU */
    SCB->VTOR = FLASH_BASE;                  /* vector table at the start of flash */
    __DSB();
    __ISB();
}

void SystemCoreClockUpdate(void)
{
    SystemCoreClock = 16000000u;
}
