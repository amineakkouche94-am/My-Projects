# Verification plan and results

| ID | What | Method | Result |
|---|---|---|---|
| ARM-T-01 | Vector table at 0x08000000, word0 = initial SP, word1 = Reset_Handler\|1, 392 bytes | ELF inspection (`test_sec1_layout.py`) | pass |
| ARM-T-02 | Stack 0x400 / heap 0x200, memory regions, PURE_ASM_LAB skips SystemInit | ELF + linker script | pass |
| ARM-T-03 | Reset → main on a Cortex-M4 SoC model | QEMU, semihosting exit code 0 | pass |
| ARM-T-04 | 42 on-target checks of the 17 assembly functions | QEMU `sec2_lab2.elf` | 42/42 |
| ARM-T-05 | Runner can fail | `sec2_lab2_forcefail.elf` exits 1 | pass |
| ARM-T-06 | 51 instruction-level tests with expected values from ARM rules (flags computed in Python) | Unicorn | 51/51 |
| ARM-T-07 | GPIO register sequence, rotation, button, model detects missing clock enable, full reset→main loop | Unicorn + register model | 6/6 |
| ARM-T-08 | USART2, NVIC pending/PRIMASK, SysTick ×10, TIM2 update ×5 | QEMU `sec567_qemu.elf` | 7/7 PASS lines |
| ARM-T-09 | Timer, PWM, BRR, frame time, ADC time, DMA event counts | host C, ASan/UBSan | 22/22 |
| ARM-T-10 | Vendored headers unchanged | SHA-256 | pass |

Worked examples behind ARM-T-09 (RM0090 formulas):
* TIM: f_update = f_TIM / ((PSC+1)(ARR+1)); 16 MHz → 1 kHz: PSC 0, ARR 15999; 1 Hz with 16-bit ARR: PSC 249, ARR 63999.
* USART (OVER8 = 0): USARTDIV = f_PCLK / (16·baud); 16 MHz, 115200 → 8.6875 → BRR = 8·16 + 11 = 0x8B, real rate 115108 Bd (−0.08 %).
* ADC: T_conv = (sampling cycles + 12) / f_ADCCLK; 3 + 12 cycles at 30 MHz = 0.5 µs.
