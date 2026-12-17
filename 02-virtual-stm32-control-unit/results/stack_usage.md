# Stack usage

Static frames: GCC `-fstack-usage` (arm-none-eabi-gcc, -O2). Measured: high-water mark of the 2048-byte main stack after each QEMU scenario (pattern 0xA5A5A5A5 painted at start-up, includes exception frames).

## QEMU image (tcu_qemu.elf): 10 largest frames

| Bytes | Function | File | Kind |
|---|---|---|---|
| 168 | `app_tick.part.0` | app.c | static |
| 152 | `tcu_format_telemetry` | tcu_protocol.c | static |
| 152 | `tcu_format_event` | tcu_protocol.c | static |
| 136 | `main` | main_qemu.c | static |
| 120 | `app_boot` | app.c | static |
| 48 | `tcu_parse_command` | tcu_protocol.c | static |
| 48 | `tcu_format_fixed` | tcu_protocol.c | static |
| 40 | `tcu_step` | tcu.c | static |
| 36 | `vworld_advance` | vworld.c | static |
| 32 | `tcu_format_u32` | tcu_protocol.c | static |

Functions with non-static frames: 0

## STM32F407 image (tcu_f407.elf): 10 largest frames

| Bytes | Function | File | Kind |
|---|---|---|---|
| 168 | `app_tick.part.0` | app.c | static |
| 152 | `tcu_format_telemetry` | tcu_protocol.c | static |
| 152 | `tcu_format_event` | tcu_protocol.c | static |
| 120 | `app_boot` | app.c | static |
| 96 | `main` | main_f407.c | static |
| 48 | `tcu_parse_command` | tcu_protocol.c | static |
| 48 | `tcu_format_fixed` | tcu_protocol.c | static |
| 40 | `tcu_step` | tcu.c | static |
| 32 | `tcu_format_u32` | tcu_protocol.c | static |
| 24 | `tcu_pi_update` | tcu_pi.c | static |

Functions with non-static frames: 0

## Measured high-water mark per QEMU scenario

| Scenario | Used [B] | Size [B] |
|---|---|---|
| disturbance | 540 | 2048 |
| heater_open | 540 | 2048 |
| heater_stuck_on | 540 | 2048 |
| nominal | 540 | 2048 |
| protocol | 540 | 2048 |
| sensor_open | 540 | 2048 |
| sensor_short | 540 | 2048 |
| sensor_stale | 540 | 2048 |
| sensor_stuck | 540 | 2048 |
| warning_recover | 540 | 2048 |
