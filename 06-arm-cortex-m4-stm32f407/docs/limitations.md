# Design limits and next steps

* **Toolchain.** The original lab used Keil µVision 5 and armasm syntax; this edition uses GNU syntax and ld. The
  footprint differs (code 96 B here against 144 B with Keil, which also links the ARM C library's `__main`); the
  report explains each difference.
* **QEMU fidelity.** `netduinoplus2` models an STM32F405 (same core, memory map, USART and timer registers as the
  F407) and does not model RCC, GPIO or DMA. Timer and SysTick periods in QEMU are instruction-counted, so timing is
  checked through register values (PSC, ARR, BRR), not wall-clock periods.
* **Unicorn.** Instruction-set level: no exceptions, NVIC, bus faults or cycle timing; those are covered on QEMU.
* **Board run.** Flash `sec3_gpio.elf` to the STM32F407G-DISC1 with OpenOCD/ST-LINK, check the LED rotation and the
  button; then add a TIM4 PWM on PD12 (the green LED, AF2) and measure it with an oscilloscope.
* **Next sections.** HAL/CubeMX variants (Section 4), DMA reception on the board (8), SPI (9), I2C (10), ADC sampling
  (11) and CAN (12). The timing formulas for timer, USART, ADC and DMA are already host-tested.
