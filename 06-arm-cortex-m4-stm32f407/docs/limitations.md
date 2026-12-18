# Design limits and next steps

* **QEMU fidelity.** `netduinoplus2` models an STM32F405 (same core, memory map, USART and timer registers as the
  F407) and does not model RCC, GPIO or DMA. Timer and SysTick periods in QEMU are instruction-counted, so timing is
  checked through register values (PSC, ARR, BRR), not wall-clock periods.
* **Unicorn.** Instruction-set level: no exceptions, NVIC, bus faults or cycle timing; those are covered on QEMU.
* **PWM output.** Add a TIM4 PWM on PD12 (the green LED, AF2) and measure duty cycle and period with an oscilloscope.
* **Next sections.** HAL/CubeMX variants (Section 4), DMA reception on the board (8), SPI (9), I2C (10), ADC sampling
  (11) and CAN (12). The timing formulas for timer, USART, ADC and DMA are already host-tested.
