# Vendored third-party files (unmodified)

| Directory | Upstream | Commit | Licence |
|---|---|---|---|
| `cmsis_core/` | https://github.com/ARM-software/CMSIS_6 (`CMSIS/Core/Include`: core_cm4.h, cmsis_compiler.h, cmsis_gcc.h, cmsis_version.h, m-profile/cmsis_gcc_m.h, armv7m_mpu.h, armv7m_cachel1.h) | `a35b6f64798d97779c69eac3f6d2a37c17455a12` | Apache-2.0 (`cmsis_core/LICENSE`) |
| `cmsis_device_f4/` | https://github.com/STMicroelectronics/cmsis-device-f4 (`Include`: stm32f4xx.h, stm32f405xx.h, stm32f407xx.h, system_stm32f4xx.h) | `8c79dcf2f1d866d139a5d66240083ae6194b6dd1` | Apache-2.0 (`cmsis_device_f4/LICENSE.md`) |

Only header files are vendored. No ST HAL, no Keil packs and no vendor startup files are included: the startup
file and linker script in `firmware/common/` are written for this repository (MIT).
SHA-256 of every vendored file: `third_party/SHA256SUMS` (checked by `tests/test_vendored.py`).

Copied from the P6 repository (`arm-cortex-m4-stm32f407`), plus `stm32f405xx.h` fetched from the same upstream
commit for the QEMU image (the netduinoplus2 machine models an STM32F405 SoC).
