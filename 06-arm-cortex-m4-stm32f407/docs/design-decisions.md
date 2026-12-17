# Design decisions

| ID | Decision | Alternatives | Reason |
|---|---|---|---|
| AD-01 | GNU toolchain (arm-none-eabi-gcc 13.2) instead of Keil MDK | Keil µVision 5 (original lab) | The GNU toolchain is free, runs on Linux and in CI, and makes every build scriptable. The footprint differences against the Keil build are explained in the report. |
| AD-02 | Own startup file generated from the CMSIS `IRQn_Type` enum | Copy ST's startup template | Shows understanding of the vector table; the generated table cannot drift from the device header. |
| AD-03 | Vendor only CMSIS headers (Apache-2.0) with hashes | Vendor the HAL / Keil packs | Redistribution is clearly permitted for the headers; nothing else is needed. |
| AD-04 | Assembly exercises as AAPCS functions | One monolithic assembly program | Each exercise can be called from C (QEMU) and from Python (Unicorn) with independent expected values. |
| AD-05 | Two independent engines (QEMU + Unicorn) | One emulator | A bug in one emulator or in the C runner would not hide a wrong result. |
| AD-06 | GPIO checked against a register model | Claim QEMU GPIO | QEMU 8.2 does not model STM32F4 GPIO; a model with stated behaviours is honest. |
| AD-07 | Peripheral formulas in portable C, host-tested | Compute inline | Testable with sanitizers; the same code runs in the firmware. |
| AD-08 | Semihosting for test output | UART only | Lets QEMU return a process exit code (pass/fail) to the test runner. |
| AD-09 | `-icount shift=0` for QEMU runs | Real-time QEMU | Deterministic instruction-counted runs; timing is checked through register values. |
