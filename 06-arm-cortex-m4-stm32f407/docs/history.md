# Project history

## Original laboratory (M1 E3A International Track)

The embedded-systems lab, Sections 1 and 2, was carried out in **Keil µVision 5** on an **STM32F407G-DISC1** board
(STM32F407VGTx) and programmed with ST-LINK (erase, program, verify). The lab report records:

| Item | Value in the lab report | 2026 GNU edition |
|---|---|---|
| Startup file | `__Vectors`, `Reset_Handler`, SystemInit/`__main` sequence; SystemInit lines commented out in the pure-assembly lab | Same flow; the `PURE_ASM_LAB` build skips `SystemInit` (`tests/test_sec1_layout.py`) |
| Stack / heap | 0x400 (1024 B) / 0x200 (512 B) | Same values in the generated GNU startup |
| Clock after reset | `SystemCoreClock` = 16 MHz (HSI) | Same value in `system_stm32f407_min.c` |
| Memory | Flash 1 MB @ 0x08000000, SRAM 128 KB @ 0x20000000, CCM 64 KB @ 0x10000000 | Same in `stm32f407vg.ld` (RM0090 / DS8626) |
| Lab 1 footprint | Code 144 B, RO-data 412 B, RW-data 0 B, ZI-data 1536 B; 0 errors, 0 warnings | Code 96 B, vector table 392 B, ZI 1540 B (comparison in the report) |

## 2026 edition (this repository)

The lab was rebuilt with the **Arm GNU toolchain** so that it builds on any Linux machine and every exercise is
checked automatically, then extended to GPIO, timers, USART and interrupts (Sections 3 and 5–7):

- own GNU start-up file generated from the CMSIS IRQ enumeration and an F407 linker script;
- Section 1 first project and 17 Section 2 Thumb-2 functions, checked by 42 on-target checks (QEMU) and 51
  instruction-level tests (Unicorn);
- register-level GPIO, USART2, SysTick, TIM2 and NVIC code, checked on a register model and on QEMU's STM32F405 model;
- peripheral formulas (timer, PWM, USART, ADC, DMA) checked on the host under ASan/UBSan.

| Artefact | Origin |
|---|---|
| `firmware/**`, `host/**`, `tests/**`, `scripts/**` | Written for this repository (MIT) |
| `third_party/**` | CMSIS-Core (Arm) and STM32F4 device headers (ST), Apache-2.0, unmodified; SHA-256 in `third_party/SHA256SUMS` |
