# Interfaces: UART protocol, data formats, C API (v1.0.0)

## UART link

115200 Bd, 8 data bits, no parity, 1 stop bit, no flow control. ASCII only.

### Host → unit (commands)

One command per line, terminated by LF (CR ignored), at most 31 characters, keywords
case-insensitive, fields separated by one or more spaces.

| Command | Argument | Effect |
|---|---|---|
| `START` | none | IDLE → RUN (PI integral reset) |
| `STOP` | none | RUN/WARNING → IDLE; accepted without effect in other states |
| `RESET` | none | FAULT → IDLE if no fault condition is present in that step |
| `STATUS` | none | one extra telemetry frame right after the control step |
| `SP <value>` | `[+-]d{1,3}(.d{1,2})?` degC | new setpoint if 20.00 ≤ value ≤ 65.00 |

Grammar errors are answered by the receive task immediately (10 ms tick resolution). Accepted
commands are executed by the next control step (≤ 100 ms), one per step. At most 4 commands wait
in the queue.

### Unit → host (frames)

`$<payload>*<XX>\r\n`, where `XX` is the XOR of all payload bytes, in two upper-case hex digits.

| Frame | Payload fields |
|---|---|
| Telemetry, every 1000 ms | `TCU,<t_ms>,<state>,<T_raw>,<T_filt>,<SP>,<duty_pct>,<latched>,<active>` |
| Event | `EVT,<t_ms>,<kind>,<arg1>[,<arg2>]` |

| Field | Format | Unit / meaning |
|---|---|---|
| `t_ms` | decimal `uint32` | ms since boot (10 ms resolution, 100 ms for control-step data) |
| `state` | `INIT`, `IDLE`, `RUN`, `WARN`, `FAULT` | controller state |
| `T_raw`, `T_filt`, `SP` | signed decimal, 2 decimals | degC; last valid sample, filtered value, setpoint |
| `duty_pct` | decimal, 1 decimal | % of full heater power (0.0–100.0) |
| `latched`, `active` | 2 hex digits | fault bit fields (below) |

| Event kind | arg1 | arg2 |
|---|---|---|
| `BOOT` | core API version (`1.0.0`) | scenario name or `stm32f407` |
| `STATE` | previous state | new state |
| `FAULT` | newly latched bits (hex) | all latched bits (hex) |
| `CMD` | `START`, `STOP`, `RESET`, `SP`, `STATUS` or `LINE` | `OK`, `REJ_STATE`, `REJ_RANGE`, `REJ_ACTIVE`, `BUSY`, `UNKNOWN`, `SYNTAX`, `LENGTH` |

Fault bits: `01` SENSOR_LOW, `02` SENSOR_HIGH, `04` STALE, `08` OVERTEMP, `10` RATE, `20` NO_RESPONSE.

Example (from `results/qemu/sensor_open.uart.txt`):

```text
$EVT,150200,FAULT,01,01*0B
$EVT,150200,STATE,RUN,FAULT*15
$TCU,151000,FAULT,45.01,44.99,45.00,0.0,01,01*0C
```

Numbers are generated from integers (no `printf`), rounding half away from zero. `-0.00` is never emitted.
The Python parser `tools/tcu_log.py` checks every checksum and field count.

## C API of the core (`tcu_core/include/tcu.h`), semantic version 1.0.0

```c
void     tcu_config_default(tcu_config_t *cfg);
uint32_t tcu_config_validate(const tcu_config_t *cfg);           /* 0 = valid */
void     tcu_init(tcu_t *t, const tcu_config_t *cfg);
void     tcu_step(tcu_t *t, const tcu_inputs_t *in, tcu_outputs_t *out);   /* once per control period */
const char *tcu_api_version(void);                                /* "1.0.0" */
```

- `tcu_inputs_t`: `adc_raw` (`uint16_t`), `sample_fresh` (`bool`), `cmd` (type + value).
- `tcu_outputs_t`: `duty` (0..1), `state`, `prev_state`, `faults_latched`, `faults_active`,
  `faults_new`, `temp_raw_c`, `temp_filt_c`, `setpoint_c`, `cmd_type`, `cmd_result`, `events`.
- No allocation, no global state (all state lives in `tcu_t`), no blocking. Not re-entrant on the
  same `tcu_t`. The caller serialises calls.
- Version rules: MAJOR changes when a field, function or behaviour that callers rely on changes;
  MINOR for compatible additions; PATCH for fixes without interface change. `tcu_core/VERSION`
  and the `TCU_API_VERSION*` macros are checked against each other by `tests/test_build.py`.
- P3 (`embedded-sil-validation`) vendors `tcu_core/` at a tagged version and verifies SHA-256 sums.
  It loads the core as a shared library (`make build/host/libtcu.so`) through Python `ctypes`.
