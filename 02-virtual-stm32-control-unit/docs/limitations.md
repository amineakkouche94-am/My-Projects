# Design limits and next steps

1. **Timing on silicon.** QEMU executes instructions exactly but is not a Cortex-M4 cycle model, so
   `overruns=0` shows that the logical 10 ms schedule holds. On the STM32F407 board the control task is
   timed with the DWT cycle counter (step 5 of [hardware-bring-up.md](hardware-bring-up.md)).
2. **Plant model.** The heater and block are a lumped first-order thermal model (C = 40 J/K,
   R_th = 2.5 K/W, P_max = 30 W). Real heaters add spatial gradients, transport delay, temperature-dependent
   losses and supply variation. On a new heater, identify the plant with a step test and repeat the SIMC
   tuning (DD-06).
3. **Sensor model.** The TMP36-style transfer function has 12-bit quantisation (0.08 degC per LSB) and
   no noise, offset or lag. P3 (`embedded-sil-validation`) adds noise, quantisation variants and sensor
   faults in a SIL harness.
4. **ADC path.** QEMU's ADC model does not represent an input (`docs/simulator-selection.md`), so the
   QEMU image reads the sensor model. The STM32F407 image reads ADC1 on PA1 with the settings of RM0090;
   its calibration against a reference thermometer is step 2 of the bring-up procedure.
5. **Stuck-sensor coverage is partial.** NO_RESPONSE detects a frozen reading only while the
   controller is saturated. A sensor that freezes during unsaturated regulation keeps the heater at
   its last duty (DD-09). Detecting it needs a model-based observer or a redundant sensor.
6. **Software cannot stop a shorted heater switch.** In `heater_stuck_on` the firmware detects
   the over-temperature and commands 0 % duty, and the block still reaches 97 degC. A product needs an
   independent hardware cut-out (thermal fuse or a second switch).
7. **Watchdog and HardFault safe state.** IWDG and the HardFault handler are part of the F407 image.
   QEMU does not model the IWDG for this SoC; the watchdog reset is step 6 of the bring-up procedure.
8. **Text protocol only.** The UART has no framing recovery beyond the line terminator, no
   authentication and no command sequence numbers. It suits a bench link, not a fieldbus.
9. **Static analysis scope.** clang-tidy and cppcheck run on the portable sources. The register-level
   HAL files are compiled with the full warning set and `-Werror`; they depend on vendor headers and are
   not passed through those analysers.
10. **Telemetry resolution.** Step metrics in the report are computed from 1 Hz telemetry frames
    (±1 s). P3 computes metrics at the 10 Hz control rate.
11. **Coding standard.** The code follows a restricted style (no heap, no recursion, fixed-width
    types, explicit casts, warnings as errors). A MISRA C:2012 checker is the next step for a
    safety-related product.
