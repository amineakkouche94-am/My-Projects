# arm-cortex-m4-stm32f407 — Cortex-M4 embedded systems on STM32F407 (architecture, assembly, start-up, peripherals)

[![CI](https://github.com/amineakkouche94-am/My-Projects/actions/workflows/06-arm-cortex-m4-stm32f407.yml/badge.svg)](https://github.com/amineakkouche94-am/My-Projects/actions/workflows/06-arm-cortex-m4-stm32f407.yml)

Programming the existing **Arm Cortex-M4F** core of the **STM32F407VG** (STM32F407G-DISC1 board): start-up and memory
map, Thumb-2 assembly, register-level GPIO, timers, USART and interrupts. Built with the **Arm GNU toolchain** and
verified on three levels: **Unicorn** (instruction set), **QEMU `netduinoplus2`** (STM32F405 SoC model) and a
**register model** for GPIO.

QEMU's `netduinoplus2` models an **STM32F405** (same Cortex-M4F core, memory map, USART and timer registers as the
F407). The original lab was done in Keil µVision 5 on an STM32F407G-DISC1 board; this version ports it to the GNU
toolchain and extends it ([history](docs/history.md), [design limits](docs/limitations.md)).

![gdb-multiarch TUI on the assembly lab running in QEMU: registers, source and the recursive lab_fact frames](docs/figures/gdb_tui_lab_fact.png)
*gdb-multiarch in TUI mode, attached to QEMU and stopped at the deepest call of the recursive `lab_fact`: registers,
source, the nested frames and the stack with each level's saved `r4` and return address (8 bytes per level).
Script: [`scripts/capture/gdb_tui_session.sh`](scripts/capture/gdb_tui_session.sh).*

## Results
| Area | Result | Level |
|---|---|---|
| Section 1: start-up, vector table, memory map | vector table @ 0x0800 0000 = 392 B (16 + 82 entries), stack 0x400, heap 0x200, reset → main on QEMU | ELF checks + emulation |
| Section 2: assembly (17 functions) | **42/42** on-target checks (QEMU) and **51/51** instruction-level tests (Unicorn); forced-failure build detected | emulation |
| Section 3: GPIO | **6/6** tests against a register model (clock first, MODER, BSRR, button, full reset→main loop) | register model |
| Sections 5–7: TIM2, USART2, SysTick, NVIC, PRIMASK | **7/7** checks on the STM32F405 model | emulation |
| Timer / USART / ADC / DMA formulas | **22/22** host checks under ASan/UBSan | host test |
| Whole suite | **69** pytest tests pass | — |

Course coverage per section: [`docs/course_map.md`](docs/course_map.md).

## Example: QEMU output (USART2), verbatim from `results/qemu/sec567_qemu.log`
```
SEC567 start (QEMU netduinoplus2 / STM32F405 model)
BRR=139
PASS pending IRQ not taken while disabled in NVIC
PASS enabled IRQ masked by PRIMASK
PASS IRQ taken after PRIMASK cleared, pending bit cleared
...
TIM2_PSC=0
TIM2_ARR=15999
PASS TIM2 update interrupt ran 5 times
SEC567_RESULT PASS
```

## Reproduce
```bash
sudo apt-get install gcc-arm-none-eabi libnewlib-arm-none-eabi qemu-system-arm   # Ubuntu 24.04
pip install unicorn==2.1.4 pytest
make all        # builds 7 firmware images with -Werror, runs 69 tests, writes results/MANIFEST.md
make report     # LaTeX report
```

## Layout
```
firmware/common        startup (generated from the CMSIS IRQ enum), linker script, minimal SystemInit, semihosting
firmware/sec1_project  pure-assembly first project (no SystemInit, as in the original lab)
firmware/sec2_assembly lab2.S (17 AAPCS functions) + on-target test runner
firmware/sec3_gpio     RCC/GPIO register-level LED and button demo
firmware/sec567_qemu   USART2, SysTick, TIM2 + NVIC demo for QEMU
host/                  portable peripheral calculations + host unit tests
tests/                 pytest: Unicorn executor, GPIO register model, QEMU runner, ELF checks, vendored hashes
third_party/           CMSIS-Core (Arm) + STM32F4 device headers (ST), Apache-2.0, unmodified
docs/ report/ results/
```

## Licence
MIT for the code in this project; vendored headers keep their Apache-2.0 licence (`third_party/VENDORED.md`).
