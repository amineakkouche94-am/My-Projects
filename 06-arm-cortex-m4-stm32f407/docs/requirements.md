# Requirements — arm-cortex-m4-stm32f407

Target: **STM32F407VGTx** (Cortex-M4F, 1 MB flash, 192 KB RAM incl. 64 KB CCM) on the STM32F407G-DISC1 board.
Execution in this repository: GNU toolchain + Unicorn (instruction set) + QEMU `netduinoplus2` (STM32F405 model).

| ID | Requirement | Section | Verified by |
|---|---|---|---|
| ARM-REQ-01 | Startup file with initial SP, 98-entry vector table (16 system + IRQ 0..81), `Reset_Handler`, weak handlers | 1 | `test_vector_table_*` |
| ARM-REQ-02 | Stack 0x400 B, heap 0x200 B (same as the original Keil startup) | 1 | `test_stack_and_heap_sizes` |
| ARM-REQ-03 | Linker script with Flash 1 MB @ 0x08000000, SRAM 128 KB @ 0x20000000, CCM 64 KB @ 0x10000000 | 1 | `test_memory_regions_in_linker_script` |
| ARM-REQ-04 | Pure-assembly build that skips `SystemInit` (as in the original lab) and reaches `main` from reset | 1 | `test_pure_asm_lab_skips_systeminit`, `test_sec1_reset_to_main` (QEMU) |
| ARM-REQ-05 | Assembly exercises: immediates, literal pool, little-endian loads with sign extension, offset/pre/post-indexed addressing, NZCV flags, IT blocks, leaf/non-leaf calls, nested calls, recursion and stack depth, LR after BL | 2 | `test_sec2_unicorn.py` (51 tests), QEMU runner (42 checks) |
| ARM-REQ-06 | Every assembly function follows the AAPCS (r4–r11 preserved, SP restored, result in r0) | 2 | `CortexM.call` asserts SP restored; called from C |
| ARM-REQ-07 | GPIO: clock enabled before configuration; PD12–15 push-pull outputs; atomic BSRR updates; PA0 input | 3 | `test_sec3_gpio_model.py` |
| ARM-REQ-08 | Timer time base PSC/ARR computed for a target update rate; PWM compare value | 5 | host tests, TIM2 on QEMU |
| ARM-REQ-09 | USART BRR for 16× / 8× oversampling with error estimate; polling transmission | 6 | host tests, USART2 on QEMU |
| ARM-REQ-10 | Interrupt chain: peripheral flag + enable → NVIC enable → PRIMASK → handler; pending bit behaviour | 7 | `test_sec567_usart_systick_tim2_nvic` |
| ARM-REQ-11 | Code builds with `-Wall -Wextra -Werror`; host code clean under ASan/UBSan | all | `make`, `test_host_unit_tests` |
| ARM-REQ-12 | Vendored CMSIS headers unmodified (SHA-256) | all | `test_vendored_hashes` |
