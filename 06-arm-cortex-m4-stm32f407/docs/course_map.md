# Course map — ARM Cortex-M4 / STM32F407 learning path (12 sections)

Work is mapped to the twelve sections of the course with the ST/Arm reference documents (RM0090, PM0214, DS8626,
UM1472). The original lab report covers Sections 1 and 2 ([history](history.md)).

| § | Topic | Work in this repository | Verification |
|---|---|---|---|
| 1 | Project: target, CMSIS-CORE, startup, memory, build, debug | Own startup (`Stack_Size 0x400`, `Heap_Size 0x200`, `__Vectors`, `Reset_Handler`), linker script with the F407 memory map, footprint comparison with the Keil build | ELF inspection + QEMU reset→main |
| 2 | ARM architecture: assembly, registers, flags, addressing, reset, subroutines, stack | 17 Thumb-2 functions (`lab2.S`) | 42 on-target checks (QEMU), 51 instruction-level tests (Unicorn) |
| 3 | GPIO registers | `gpio_led.c`: RCC clock enable, MODER/OTYPER/OSPEEDR/PUPDR, BSRR/IDR; LEDs PD12–15, button PA0 | Unicorn + Python register model (6 tests) |
| 5 | Timer | `timer_timebase`, `timer_pwm_ccr`; TIM2 update interrupt | Host tests + QEMU |
| 6 | USART | `usart_brr`, `uart_frame_ns`; USART2 polling TX | Host tests + QEMU |
| 7 | Interrupts | NVIC pending/enable, PRIMASK, SysTick and TIM2 handlers | QEMU |
| 8 | DMA with USART | CPU-event comparison polling / byte IRQ / DMA (`uart_rx_cpu_events`) | Host tests |
| 11 | ADC | Conversion time (`adc_conv_ns`, RM0090 formula) | Host tests |

Next sections: HAL and CubeMX variants (4), SPI (9), I2C (10) and CAN (12); see [design limits](limitations.md).
