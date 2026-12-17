# Board bring-up procedure (STM32F407VG, STM32F4-Discovery layout)

The board image `build/fw/tcu_f407.elf` is built by `make fw`. Pin map: [architecture.md](architecture.md#pin-map-stm32f407vg-stm32f4-discovery-layout).

| Step | What | Equipment | Pass criterion |
|---|---|---|---|
| 1 | Flash `tcu_f407.elf` (`openocd -f board/stm32f4discovery.cfg -c "program build/fw/tcu_f407.elf verify reset exit"`), open USART2 (PA2/PA3) at 115200 8N1 | ST-LINK, 3.3 V USB-UART adapter | `$EVT,0,BOOT,1.0.0,stm32f407` then one `$TCU` frame per second, blue LED (IDLE) on |
| 2 | ADC path: TMP36 on PA1, compare the reported temperature with a reference thermometer at room temperature and in warm water | TMP36, reference thermometer | difference ≤ 2 °C (TMP36 datasheet accuracy) |
| 3 | Sensor faults: during RUN, short PA1 to GND, then (after `RESET`) to 3.3 V | wire | fault bit `01` SENSOR_LOW / `02` SENSOR_HIGH within 0.3 s, state FAULT, red LED, duty 0 |
| 4 | PWM: `SP 40`, `START`, probe PB4 | oscilloscope | 1 kHz, duty matches the `$TCU` duty field ±1 % |
| 5 | Control-task timing: enable DWT->CYCCNT around `tcu_step` and print the maximum | debugger or UART | worst case well below the 100 ms control period |
| 6 | Watchdog: halt the scheduler with the debugger, release | debugger | reset after about 0.5 s (IWDG prescaler 32, reload 500), `$EVT,0,BOOT,…` again |
| 7 | Plant identification: open-loop 50 % duty step on the real heater | heater, MOSFET driver | fit τ and gain, retune with the SIMC rule (DD-06) |
