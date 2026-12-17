# Simulator selection: why QEMU `netduinoplus2` (STM32F405) and not an STM32F407 simulator

## Requirement

The first plan was a browser simulator (Wokwi or similar) running an STM32F407 target. If the
F407 is not supported, a different MCU must not be presented as an F407, and the substitute must
be documented.

## What was checked (2026-12)

| Option | STM32F407? | Usable here? | Evidence |
|---|---|---|---|
| Wokwi (browser) | **No.** Its supported-hardware table lists STM32C031, STM32L031 and STM32F103C8 (Blue Pill). | No. The CLI/CI runner needs an account token, which is not available in this environment. | [Wokwi supported hardware](https://docs.wokwi.com/getting-started/supported-hardware), [Blue Pill part](https://docs.wokwi.com/parts/board-stm32-bluepill) |
| QEMU 8.2.2 `netduinoplus2` | **No: STM32F405RGT6.** Same Cortex-M4F core and the same USART2/TIM3/SysTick register map as the F407 (RM0090 covers both). | **Yes.** Installed, scriptable, deterministic with `-icount`. | [QEMU STM32 boards](https://www.qemu.org/docs/master/system/arm/stm32.html) |
| Renode | n/a | Not installed. | none |

## Decision

1. **Virtual target:** QEMU `netduinoplus2`, named as an **STM32F405 model** everywhere. The QEMU
   image is compiled with `-DSTM32F405xx` against `stm32f405xx.h`, and its startup file is generated
   from that header.
2. **STM32F407 image:** a separate image built with `-DSTM32F407xx` and `hal/stm32f407/`
   (ADC1, TIM3 PWM, USART2, GPIO LEDs, IWDG). Its board bring-up
   procedure is in [hardware-bring-up.md](hardware-bring-up.md).
3. **Shared code:** both images link the same `tcu_core/`, `app/app.c` and `hal/stm32f4/`
   drivers. Only the sensor and indicator back end differs.

## What QEMU models, and how the firmware deals with the gaps

| Peripheral | QEMU 8.2 behaviour (observed or documented) | Consequence |
|---|---|---|
| USART2 TX/RX | Modelled. QEMU's second serial port maps to USART2. | Telemetry and commands use the real register path (`tests/test_interactive.py`). |
| SysTick, NVIC, WFI | Modelled. With `-icount shift=0,sleep=off`, virtual time is deterministic. | The 10 ms scheduler runs on real SysTick interrupts. |
| TIM3 | Registers modelled, no output pin. | The PWM duty is written to CCR1. The plant model reads it back from CCR1/(ARR+1). |
| ADC1 | **Not an analogue input.** The probe in `firmware/probe/` read 7, 14, 21, … 56 on eight conversions, and EOC never set (`results/qemu/probe_adc.txt`, `tests/test_qemu_adc_probe.py`). | The QEMU HAL takes the sample from `app/vworld.c` (plant + sensor model) instead. |
| GPIO | Listed as unimplemented in the QEMU STM32 documentation. | The LEDs are not driven in the QEMU image. The state is reported in telemetry. |
| RCC, PLL | Clock enables are written as on silicon. Clock frequencies are not modelled faithfully. | The firmware schedule counts SysTick ticks. It does not depend on wall-clock frequency. |

## What the QEMU runs cover

- Firmware logic, scheduling, UART protocol and the register-level drivers for USART2/TIM3/SysTick,
  checked automatically on the emulated STM32F405.
- Analogue accuracy, cycle timing and the STM32F407 ADC path are covered by the board bring-up
  procedure ([hardware-bring-up.md](hardware-bring-up.md)), because QEMU is instruction-accurate
  but not cycle-accurate and has no analogue ADC input.
