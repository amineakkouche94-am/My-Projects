# I/O list and tag list

The PLC (OpenPLC v3 runtime) is a Modbus TCP **master** of one remote I/O station (simulated, `sim/io_station.py`)
and a Modbus TCP **server** for the HMI. Addresses below are the ones in `plc/tt100.st` and `plc/mbconfig.cfg`;
`tests/test_plc_program.py` checks that the program, the station and the HMI client agree.

## Field I/O (remote I/O station RIO1, 127.0.0.1:5502, unit 1, polled every 100 ms)

Safety-relevant contacts are normally closed (1 = healthy) so that a broken wire reads as the unsafe state.

| PLC address | Modbus (station) | Tag | Type | Description | Healthy / active state |
|---|---|---|---|---|---|
| %IX100.0 | discrete input 0 (10001) | ES_OK | BOOL | emergency stop chain closed (NC) | 1 = healthy |
| %IX100.1 | discrete input 1 (10002) | P101_RUN_FB | BOOL | pump contactor auxiliary contact | 1 = running |
| %IX100.2 | discrete input 2 (10003) | P101_OL_OK | BOOL | thermal overload relay (NC) | 1 = healthy |
| %IX100.3 | discrete input 3 (10004) | LSL101_OK | BOOL | T-101 low-level switch, liquid present (10 %) | 1 = level above switch |
| %IX100.4 | discrete input 4 (10005) | LSHH201_OK | BOOL | T-201 high-high switch (NC, 95 %) | 1 = healthy, below switch |
| %IX100.5 | discrete input 5 (10006) | ZSO101 | BOOL | XV-101 open limit switch | 1 = fully open |
| %IX100.6 | discrete input 6 (10007) | ZSO102 | BOOL | XV-102 open limit switch | 1 = fully open |
| %IX100.7 | discrete input 7 (10008) | ZSO201 | BOOL | XV-201 open limit switch | 1 = fully open |
| %IW100 | input register 0 (30001) | LT101_RAW | UINT | LT-101 loop current in uA, 4000..20000 = 0..100 % | 3600..21000 valid |
| %IW101 | input register 1 (30002) | LT201_RAW | UINT | LT-201 loop current in uA | 3600..21000 valid |
| %IW102 | input register 2 (30003) | IO_HEARTBEAT | UINT | station counter, +1 every 100 ms | must change |
| %QX100.0 | coil 0 (00001) | P101_RUN | BOOL | pump contactor coil | 1 = run |
| %QX100.1 | coil 1 (00002) | XV101_OPEN | BOOL | refill valve solenoid (spring return) | 1 = open |
| %QX100.2 | coil 2 (00003) | XV102_OPEN | BOOL | transfer valve solenoid (spring return) | 1 = open |
| %QX100.3 | coil 3 (00004) | XV201_OPEN | BOOL | consumer valve solenoid (spring return) | 1 = open |
| %QX100.4 | coil 4 (00005) | HORN | BOOL | audible alarm | 1 = sounding |
| %QX100.5 | coil 5 (00006) | BEACON | BOOL | trip beacon | 1 = on |

All outputs are energise-to-act: de-energised (station watchdog, controller stop, trip) is the safe state.

## HMI interface (OpenPLC Modbus server, TCP 5020, holding registers 1024 + n = %MWn)

| PLC address | Holding register | Tag | Direction | Content |
|---|---|---|---|---|
| %MW0 | 1024 | HMI_CMD | HMI -> PLC | command bits, consumed every scan: 0 START, 1 STOP, 2 RESET, 3 ACK, 4 AUTO, 5 MANUAL, 6 CONSUMER_ON, 7 CONSUMER_OFF |
| %MW1 | 1025 | HMI_MAN | HMI -> PLC | manual requests (MANUAL only): 0 P-101, 1 XV-101, 2 XV-102, 3 XV-201 |
| %MW2 | 1026 | HMI_SP_LOW | HMI <-> PLC | T-201 fill start, 0.1 % (written with FC16 together with %MW3) |
| %MW3 | 1027 | HMI_SP_HIGH | HMI <-> PLC | T-201 fill stop, 0.1 % |
| %MW10 | 1034 | HMI_STATE | PLC -> HMI | 0 STOPPED, 1 IDLE, 2 OPEN_VALVE, 3 TRANSFER, 4 STOP_PUMP, 5 CLOSE_VALVE, 9 TRIP |
| %MW11 | 1035 | HMI_MODE | PLC -> HMI | bit 0 AUTO, 1 running, 2 consumer enabled, 3 I/O communication healthy |
| %MW12 | 1036 | HMI_ALARMS | PLC -> HMI | active alarms, bit = alarm number ([alarms.md](alarms.md)) |
| %MW13 | 1037 | HMI_UNACK | PLC -> HMI | unacknowledged alarms |
| %MW14 | 1038 | HMI_LVL101 | PLC -> HMI | T-101 level, 0.1 % |
| %MW15 | 1039 | HMI_LVL201 | PLC -> HMI | T-201 level, 0.1 % |
| %MW16 | 1040 | HMI_OUTPUTS | PLC -> HMI | output image, bit order as %QX100.0..5 |
| %MW17 | 1041 | HMI_INPUTS | PLC -> HMI | input image, bit order as %IX100.0..7 |
| %MW18 | 1042 | HMI_INTERLOCKS | PLC -> HMI | active interlocks, bit 0 = IL1 .. bit 5 = IL6 |
| %MW19 | 1043 | HMI_PLC_HB | PLC -> HMI | +1 every scan (stale-data detection, scan-rate measurement) |
| %MW20 | 1044 | HMI_RESULT | PLC -> HMI | result of the last command (the HMI clears it before each request) |
| %MW21 | 1045 | HMI_P101_STARTS | PLC -> HMI | pump start counter |
| %MW22 | 1046 | HMI_P101_RUN_S | PLC -> HMI | pump run time, s |
| %MW23 | 1047 | HMI_FIRST_OUT | PLC -> HMI | first trip since the last reset (16#FFFF = none) |
| %MW24 | 1048 | HMI_SP_ECHO_LOW | PLC -> HMI | active SP_LOW, 0.1 % |
| %MW25 | 1049 | HMI_SP_ECHO_HIGH | PLC -> HMI | active SP_HIGH, 0.1 % |

Result codes (%MW20): 1 OK, 2 START refused (not in AUTO), 3 START refused (trip latched), 4 START refused
(permissive missing), 5 manual request refused in AUTO, 6 setpoint out of range (restored), 7 RESET refused
(trip cause present), 8 conflict: START and STOP together, STOP executed.

Note on addressing: mbpoll and many HMI packages count holding registers from 1, so %MW10 is "40001 + 1034" =
reference 1035 there; pymodbus and the Modbus PDU count from 0 (address 1034).

## Internal tags (VAR_GLOBAL, not mapped)

`lvl101`, `lvl201` (REAL, %), `sp_low`, `sp_high` (REAL, %), `mode_auto`, `auto_run`, `trip`,
`consumer_enable`, `comm_ok` (BOOL), `cmd_p101`, `cmd_xv101`, `cmd_xv102`, `cmd_xv201` (BOOL, output
requests after interlocks, used by the discrepancy monitors one scan later), `seq_idle`, `seq_open_valve`,
`seq_transfer`, `seq_stop_pump`, `seq_close_valve` (BOOL, active SFC step published as Boolean actions).
