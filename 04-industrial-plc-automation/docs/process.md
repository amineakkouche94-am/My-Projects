# Process description and simulation model

The TT-100 unit is a training-rig sized two-tank transfer system, modelled in `sim/process.py`. Sizes and device
behaviour are chosen to make the control problem realistic.

## Simplified P&ID

```
 mains --[XV-101]--+                                   +--> (XV-102 discharge into T-201 top)
                   v                                   |
              +---------+                        +---------+
              |  T-101  | LT-101 (4-20 mA)       |  T-201  | LT-201 (4-20 mA)
              |  60 L   | LSL-101 at 10 %        |  40 L   | LSHH-201 at 95 % (NC)
              +----+----+                        +----+----+
                   |                                  |
                   +--(P-101)--[XV-102]---------------+      +--[XV-201]--> consumer
                       M, OL relay, run feedback             (bottom outlet of T-201)

 E-stop chain (NC) and overload relay (NC) are wired in series with the P-101 contactor coil.
```

## Devices

| Tag | Device | Model behaviour |
|---|---|---|
| T-101 | feed tank, 60 L | volume balance, overflow counted as spilled volume (test oracle) |
| T-201 | day tank, 40 L | volume balance, overflow counted as spilled volume (test oracle) |
| P-101 | transfer pump, 1.0 L/s with XV-102 fully open | flow proportional to XV-102 position; 0.4 s from contactor to run feedback; no flow below 5 % in T-101 and the time is counted as dry running (test oracle) |
| XV-101 | refill valve, 0.6 L/s from mains | on/off, spring return, 1 s full stroke, open limit switch |
| XV-102 | transfer valve | on/off, spring return, 1 s full stroke, open limit switch only |
| XV-201 | consumer valve, demand 0.3 L/s (scenario input) | on/off, spring return, 1 s full stroke, open limit switch |
| LT-101, LT-201 | level transmitters | 4-20 mA loops reported in uA; 0 mA on wire break; can be frozen |
| LSL-101 | low-level switch at 10 % | 1 = liquid present |
| LSHH-201 | high-high switch at 95 % | normally closed; a broken wire reads tripped |
| E-stop, OL | emergency stop chain, thermal overload relay | normally closed, open the contactor directly (hardwired) |

## Fault injection (`Plant.inject`)

| Fault | Effect | Scenario |
|---|---|---|
| `estop` | chain open: contactor drops, ES_OK = 0 | S06 |
| `pump_no_start` | contactor closed, motor does not turn (no feedback, no flow) | S09 |
| `pump_overload` | OL contact opens: contactor drops, P101_OL_OK = 0 | S10 |
| `pump_welded` | contactor contacts welded: motor keeps running when de-energised | S17 |
| `valve_stuck_closed` / `valve_stuck_open` | valve ignores its command | S04, S11, S12 |
| `lt_wire_break` | loop current 0 mA | S15 |
| `lt_stuck` | transmitter output frozen at its present value | S13, S14 |
| `lshh_fail` | high-high switch wire broken (reads tripped) | S16 |
| link down (station) | the I/O station closes its Modbus server and every connection | S07 |
| controller power loss | the OpenPLC runtime process is killed (SIGKILL) | S08 |

## Real-time coupling

The remote I/O station (`sim/io_station.py`) steps the model every 100 ms in ten 10 ms sub-steps, applies the
coils written by the PLC (unless its module watchdog has tripped), and publishes discrete inputs, input
registers and a heartbeat counter. The PLC scans every 20 ms and the OpenPLC Modbus master polls the station
every 100 ms (FC02 discrete inputs, FC15 coils, FC04 input registers, in that order). Everything runs in wall
clock time; no time scaling is used, so the measured reaction times include real Modbus and scheduling delays
on the test host.
