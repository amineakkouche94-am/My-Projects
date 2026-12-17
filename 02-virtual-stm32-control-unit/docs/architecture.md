# Architecture

## Block diagram

```mermaid
flowchart LR
  subgraph PLANT["Virtual world (app/vworld.c)"]
    H["Heater model<br/>P = duty x 30 W"] --> TH["Thermal mass<br/>C dT/dt = P - (T - Tamb)/Rth"]
    TH --> S["Sensor + ADC model<br/>0.5 V + 10 mV/degC, 12 bit"]
    OP["Operator script<br/>(command lines)"]
  end
  subgraph MCU["Firmware (same sources on host, QEMU F405, F407 build)"]
    HAL["HAL<br/>hal_host | hal_qemu | hal_f407"]
    APP["app.c scheduler<br/>10 ms tick"]
    CORE["tcu_core v1.0.0<br/>signal, supervision, FSM, PI, protocol"]
  end
  S -- "raw count, fresh flag" --> HAL
  OP -- "UART bytes" --> HAL
  HAL --> APP --> CORE
  CORE -- "duty, state, faults" --> APP
  APP -- "PWM CCR1" --> HAL --> H
  APP -- "$TCU / $EVT frames" --> HAL -- "USART2" --> HOST["Host: tests, logs, plots"]
```

On the STM32F407 board build, the virtual world is replaced by ADC1 on PA1 and the
TIM3 CH1 output on PB4. Commands arrive on USART2 RX only.

## Software layers

| Layer | Files | Depends on | Runs on |
|---|---|---|---|
| Core (portable C11) | `tcu_core/include/tcu.h`, `tcu_protocol.h`, `tcu_core/src/*.c` | C standard headers only | host, Cortex-M4F; vendored by P3 |
| Application | `app/app.c`, `app/app.h`, `app/hal.h` | core + HAL interface | all targets |
| Virtual world | `app/vworld.c`, `app/scenarios.c` | nothing | host and QEMU images only |
| HAL, host | `hal/host/hal_host.c` | vworld, stdio | Linux |
| HAL, QEMU F405 | `hal/qemu_f405/hal_qemu.c` + `hal/stm32f4/stm32f4_periph.c` | CMSIS `stm32f405xx.h` | QEMU `netduinoplus2` |
| HAL, STM32F407 | `hal/stm32f407/hal_f407.c` + `hal/stm32f4/stm32f4_periph.c` | CMSIS `stm32f407xx.h` | board image |
| Start-up | `firmware/common/startup_stm32f40{5,7}_gnu.S` (generated), linker script, `system_stm32f4_min.c`, `libc_min.c` | none | targets |

`main.c` is split by target (`firmware/main_qemu.c`, `firmware/main_f407.c`, `host/tcu_sim.c`). Each
is under 120 lines and only wires the layers together. No source file mixes hardware access
with control logic.

## Core data flow (one `tcu_step`, every 100 ms)

1. **Sample processing:** freshness counter, range window with a 3-sample debounce, conversion
   raw → V → degC, rate check against the previous valid sample, EMA filter.
2. **Fault evaluation:** active conditions are OR-ed into the latched set. Newly latched bits are reported.
3. **Command:** START / STOP / RESET / SP / STATUS, with a result code.
4. **State machine:** a latched fault forces FAULT. Otherwise INIT → IDLE after 5 valid samples,
   RUN ↔ WARNING with hysteresis.
5. **Control:** PI in RUN/WARNING (upper limit 1.0 or 0.3). Duty 0 and integral reset otherwise.

## State machine

```mermaid
stateDiagram-v2
  [*] --> INIT
  INIT --> IDLE: 5 valid samples
  IDLE --> RUN: START
  RUN --> IDLE: STOP
  RUN --> WARNING: T_filt >= 70 degC
  WARNING --> RUN: T_filt < 68 degC
  WARNING --> IDLE: STOP
  INIT --> FAULT: fault latched
  IDLE --> FAULT: fault latched
  RUN --> FAULT: fault latched
  WARNING --> FAULT: fault latched
  FAULT --> IDLE: RESET and no active condition
```

| State | Heater duty | Accepted commands (others → result) |
|---|---|---|
| INIT | 0 | SP, STOP (no effect), STATUS; START → REJ_STATE; RESET → REJ_STATE |
| IDLE | 0 | START, SP, STOP (no effect), STATUS; RESET → REJ_STATE |
| RUN | PI, ≤ 1.0 | STOP, SP, STATUS; START, RESET → REJ_STATE |
| WARNING | PI, ≤ 0.3 | STOP, SP, STATUS; START, RESET → REJ_STATE |
| FAULT | 0 | RESET (→ REJ_ACTIVE while a condition is present), SP, STOP (no effect), STATUS; START → REJ_STATE |

## Timing

```text
tick (SysTick)  |    |    |    |    |    |    |    |    |    |    |    |    |   every 10 ms
UART RX drain   x    x    x    x    x    x    x    x    x    x    x    x    x    every tick, <= 128 bytes
control step    C                                            C                every 100 ms (ticks 10, 20, ...)
telemetry                                                          (every 100th tick, after C)
command "START" arrives at tick k  ->  queued  ->  executed by the next C (latency <= 100 ms)
```

- The control step reads the sample taken in that tick, so sample-to-actuation latency is one tick.
  The plant sees the new CCR1 from the next tick onwards (zero-order hold).
- A tick that arrives while the previous one is still being processed is counted in
  `stats.overruns`. Tasks run once per crossed boundary, and missed steps are not replayed.
  All QEMU scenarios report `overruns=0` (`results/qemu/*.semihost.txt`).
- `hal_wait_tick()` closes the race between the tick test and `WFI` by masking interrupts
  (PRIMASK), executing WFI, then unmasking. A pending interrupt still wakes the core.

## Pin map (STM32F407VG, STM32F4-Discovery layout)

| Pin | Function | AF | Signal |
|---|---|---|---|
| PA1 | ADC1_IN1 | analogue | sensor output 0.1–1.75 V |
| PB4 | TIM3_CH1 | AF2 | heater gate-driver input, 1 kHz PWM, active high (gate needs an external pull-down) |
| PA2 | USART2_TX | AF7 | telemetry, 115200 8N1, 3.3 V |
| PA3 | USART2_RX | AF7 | commands |
| PD12 / PD13 / PD14 / PD15 | GPIO out | n/a | RUN (green) / WARNING (orange) / FAULT (red) / IDLE (blue) LEDs |

The clock is the 16 MHz HSI with no PLL. Peripheral settings: USART2 BRR = 0x8B (115108 Bd, −0.08 %);
TIM3 PSC = 15, ARR = 999; ADC1 PCLK2/2 = 8 MHz with 480-cycle sampling; IWDG of about 0.5 s,
refreshed in the control path.

## Memory (measured from the build, `results/build/`)

| Image | text | data | bss | Notes |
|---|---|---|---|---|
| `tcu_qemu.elf` | 10 122 B | 4 B | 2 688 B | includes the virtual world and 10 scenarios |
| `tcu_f407.elf` | 6 390 B | 4 B | 2 348 B | board image |
| `tcu_core_cm4.a` | 4 325 B (sum of objects) | 0 | 0 | core alone, `-O2` |

Main stack: 2 048 B, measured high-water mark 540 B in every QEMU scenario (`results/stack_usage.md`).
No heap, no C library: `memcpy`/`memset`/`memmove` come from `libc_min.c`.
