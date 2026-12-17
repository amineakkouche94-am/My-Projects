# Architecture

```
firmware/
  common/   startup_stm32f407_gnu.S (generated from the CMSIS IRQn enum), stm32f407vg.ld,
            system_stm32f407_min.c (SystemCoreClock = 16 MHz HSI, FPU enable, VTOR), semihost.c
  sec1_project/  lab1_main.S   pure-assembly main (PURE_ASM_LAB: no SystemInit)
  sec2_assembly/ lab2.S        17 AAPCS functions + main.c on-target test runner (semihosting)
  sec3_gpio/     gpio_led.c    RCC + GPIO register programming via the CMSIS device header
  sec567_qemu/   main.c        USART2, SysTick, TIM2 + NVIC on the QEMU STM32F405 model
host/src/periph_calc.c         timer / USART / ADC / DMA calculations (portable C, also linked in firmware)
third_party/                   CMSIS-Core (Arm) and STM32F4 device headers (ST), Apache-2.0, unmodified
tests/                         pytest: Unicorn executor, GPIO register model, QEMU runner, ELF checks
```

## Three execution levels, three different claims
| Level | Tool | What it proves | What it does not prove |
|---|---|---|---|
| Instruction set | Unicorn 2.1 (Thumb-2, M-class) | the assembly computes the right values, flags and stack effects | timing, exceptions, peripherals |
| SoC model | QEMU 8.2 `netduinoplus2` = STM32F405 | reset through the vector table, NVIC/SysTick behaviour, USART2 and TIM2 register-level operation | STM32F407-specific blocks, GPIO, RCC, real clock timing |
| Register model | Python model in `test_sec3_gpio_model.py` | GPIO register programming sequence (clock first, MODER, BSRR) | electrical behaviour of a pin |

Why the STM32F405 model is acceptable for these tests: same Cortex-M4F core, same flash/SRAM/CCM addresses
and the same USART2/TIM2 register layout as the F407 (the F407 adds Ethernet and the camera interface,
which are not used here). The difference is stated wherever QEMU results appear.

## Reset sequence (Section 1)
1. Core reads word 0 of the vector table (aliased at 0x0000_0000 from 0x0800_0000): initial MSP = `__initial_sp`.
2. Core reads word 1: `Reset_Handler | 1` (Thumb bit) and branches there.
3. `Reset_Handler` copies `.data` from flash to SRAM, zeroes `.bss`, calls `SystemInit` (not in the pure-assembly
   lab), then `main`.

## Memory map used
| Region | Address | Size | Used for |
|---|---|---|---|
| Flash | 0x0800_0000 | 1 MB | vector table, code, rodata, .data initial values |
| SRAM1+SRAM2 | 0x2000_0000 | 128 KB | .data, .bss, heap (0x200), stack (0x400) |
| CCM RAM | 0x1000_0000 | 64 KB | available for CPU-only data (`.ccmram`), not reachable by DMA |
| Peripherals | 0x4000_0000 | — | APB1 (USART2 0x4000_4400, TIM2 0x4000_0000), AHB1 (GPIOA 0x4002_0000, GPIOD 0x4002_0C00, RCC 0x4002_3800) |
| System control space | 0xE000_E000 | — | SysTick, NVIC, SCB (CPACR, VTOR) |
