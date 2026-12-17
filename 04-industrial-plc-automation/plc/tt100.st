(* ============================================================================================
   TT-100 two-tank transfer unit -- IEC 61131-3 program for the OpenPLC v3 runtime (MatIEC).

   Educational / virtual implementation. The process, its field devices and its faults are
   simulated (sim/). This is not a commissioned installation and carries no safety rating.

   Structure (one cyclic task, 20 ms, executed in this order):
     PRG_Supervision  (ST)  input scaling and validation, HMI commands, modes, alarms, trips
     PRG_Sequence     (SFC) automatic transfer sequence (GRAFCET G1 in docs/grafcet.md)
     PRG_Outputs      (ST)  output arbitration: sequence / manual, interlocks, safe state, status

   I/O: remote I/O station polled by the OpenPLC Modbus master (plc/mbconfig.cfg)
        %IX100.x discrete inputs, %IW100.. input registers, %QX100.x coils.
   HMI: OpenPLC Modbus server, memory words %MW0..%MW29 (holding registers 1024..1053).
   Tag list and addresses: docs/io-list.md. Alarm and interlock matrices: docs/alarms.md.
   ============================================================================================ *)

FUNCTION_BLOCK FB_AnalogIn
  (* 4-20 mA level transmitter. raw = loop current in microamps (4000..20000 for 0..100 %).
     NAMUR NE 43: below 3.6 mA or above 21.0 mA is a signal fault (wire break, short, failure). *)
  VAR_INPUT
    raw : UINT;
  END_VAR
  VAR_OUTPUT
    pct : REAL;       (* 0..100 %, last good value is held while the signal is faulty *)
    fault : BOOL;
  END_VAR
  VAR
    x : REAL;
  END_VAR
  fault := (raw < 3600) OR (raw > 21000);
  IF NOT fault THEN
    x := (UINT_TO_REAL(raw) - 4000.0) / 160.0;
    IF x < 0.0 THEN x := 0.0; END_IF;
    IF x > 100.0 THEN x := 100.0; END_IF;
    pct := x;
  END_IF;
END_FUNCTION_BLOCK

FUNCTION_BLOCK FB_Discrepancy
  (* Command / feedback discrepancy for a pump (run feedback) or a valve (open limit switch). *)
  VAR_INPUT
    cmd : BOOL;
    fb : BOOL;
    delay : TIME;
  END_VAR
  VAR_OUTPUT
    fault : BOOL;
  END_VAR
  VAR
    t_on : TON;
    t_off : TON;
  END_VAR
  t_on(IN := cmd AND NOT fb, PT := delay);
  t_off(IN := (NOT cmd) AND fb, PT := delay);
  fault := t_on.Q OR t_off.Q;
END_FUNCTION_BLOCK

PROGRAM PRG_Supervision
  VAR_EXTERNAL
    (* field inputs *)
    ES_OK : BOOL;
    P101_RUN_FB : BOOL;
    P101_OL_OK : BOOL;
    LSL101_OK : BOOL;
    LSHH201_OK : BOOL;
    ZSO101 : BOOL;
    ZSO102 : BOOL;
    ZSO201 : BOOL;
    LT101_RAW : UINT;
    LT201_RAW : UINT;
    IO_HEARTBEAT : UINT;
    (* HMI words *)
    HMI_CMD : WORD;
    HMI_MAN : WORD;
    HMI_SP_LOW : UINT;
    HMI_SP_HIGH : UINT;
    HMI_ALARMS : WORD;
    HMI_UNACK : WORD;
    HMI_RESULT : UINT;
    HMI_FIRST_OUT : UINT;
    (* shared state *)
    lvl101 : REAL;
    lvl201 : REAL;
    sp_low : REAL;
    sp_high : REAL;
    mode_auto : BOOL;
    auto_run : BOOL;
    trip : BOOL;
    consumer_enable : BOOL;
    cmd_p101 : BOOL;
    cmd_xv101 : BOOL;
    cmd_xv102 : BOOL;
    cmd_xv201 : BOOL;
    seq_transfer : BOOL;
    comm_ok : BOOL;
  END_VAR
  VAR
    ai101 : FB_AnalogIn;
    ai201 : FB_AnalogIn;
    al_active : ARRAY[0..15] OF BOOL;   (* MatIEC has no arrays of FB instances: alarm state in arrays *)
    al_unack : ARRAY[0..15] OF BOOL;
    al_prev : ARRAY[0..15] OF BOOL;
    is_trip : BOOL;
    disc_p101 : FB_Discrepancy;
    disc_xv101 : FB_Discrepancy;
    disc_xv102 : FB_Discrepancy;
    disc_xv201 : FB_Discrepancy;
    c_start, c_stop, c_reset, c_ack, c_auto, c_manual, c_consumer_on, c_consumer_off : BOOL;
    init_done : BOOL := FALSE;
    t_startup : TON;
    hb_last : UINT;
    t_hb : TON;
    t_norise : TON;
    lvl_ref : REAL;
    t_disagree_low : TON;
    t_disagree_high : TON;
    cond : ARRAY[0..15] OF BOOL;
    trips_mask : WORD := 16#01FF;   (* alarms 0..8 are trips *)
    i : INT;
    w_act, w_unack, bit : WORD;
    new_low, new_high : REAL;
    first_out_set : BOOL;
  END_VAR

  (* ---- first scan: defaults to the HMI setpoint words *)
  IF NOT init_done THEN
    HMI_SP_LOW := 300;  HMI_SP_HIGH := 800;  sp_low := 30.0;  sp_high := 80.0;
    HMI_CMD := 0;  HMI_MAN := 0;  HMI_RESULT := 0;  HMI_FIRST_OUT := 16#FFFF;
    mode_auto := FALSE;  auto_run := FALSE;  consumer_enable := FALSE;
    init_done := TRUE;
  END_IF;

  (* ---- analogue inputs *)
  ai101(raw := LT101_RAW);  lvl101 := ai101.pct;
  ai201(raw := LT201_RAW);  lvl201 := ai201.pct;

  (* ---- communication watchdog on the I/O station heartbeat (1 s), armed 2 s after start *)
  t_startup(IN := TRUE, PT := T#2s);
  t_hb(IN := IO_HEARTBEAT = hb_last, PT := T#1s);
  hb_last := IO_HEARTBEAT;
  comm_ok := t_startup.Q AND NOT t_hb.Q;

  (* ---- HMI command word: bits are consumed every scan; STOP beats START, MANUAL beats AUTO *)
  c_start := (HMI_CMD AND 16#0001) <> 0;
  c_stop := (HMI_CMD AND 16#0002) <> 0;
  c_reset := (HMI_CMD AND 16#0004) <> 0;
  c_ack := (HMI_CMD AND 16#0008) <> 0;
  c_auto := (HMI_CMD AND 16#0010) <> 0;
  c_manual := (HMI_CMD AND 16#0020) <> 0;
  c_consumer_on := (HMI_CMD AND 16#0040) <> 0;
  c_consumer_off := (HMI_CMD AND 16#0080) <> 0;
  HMI_CMD := 0;

  (* ---- device discrepancy monitoring (uses the commands of the previous scan) *)
  disc_p101(cmd := cmd_p101, fb := P101_RUN_FB, delay := T#2s);
  disc_xv101(cmd := cmd_xv101, fb := ZSO101, delay := T#3s);
  disc_xv102(cmd := cmd_xv102, fb := ZSO102, delay := T#3s);
  disc_xv201(cmd := cmd_xv201, fb := ZSO201, delay := T#3s);

  (* ---- plausibility of T-201 level: no rise while transferring (LT-201 stuck or no flow) *)
  t_norise(IN := seq_transfer AND P101_RUN_FB AND ZSO102, PT := T#15s);
  IF NOT (seq_transfer AND P101_RUN_FB AND ZSO102) THEN
    lvl_ref := lvl201;
  END_IF;
  cond[7] := FALSE;
  IF t_norise.Q THEN
    IF lvl201 - lvl_ref < 2.0 THEN
      cond[7] := TRUE;
    END_IF;
  END_IF;
  (* LT-201 against the independent high-high switch *)
  t_disagree_low(IN := (NOT LSHH201_OK) AND (lvl201 < 80.0) AND comm_ok, PT := T#2s);
  t_disagree_high(IN := LSHH201_OK AND (lvl201 > 98.0) AND comm_ok, PT := T#5s);

  (* ---- alarm conditions (docs/alarms.md); field-input alarms are suppressed without comms *)
  cond[0] := NOT ES_OK AND comm_ok;
  cond[1] := t_startup.Q AND NOT comm_ok;
  cond[2] := ai101.fault AND comm_ok;
  cond[3] := ai201.fault AND comm_ok;
  cond[4] := NOT P101_OL_OK AND comm_ok;
  cond[5] := disc_p101.fault AND comm_ok;
  cond[6] := disc_xv102.fault AND comm_ok;
  cond[8] := t_disagree_low.Q OR t_disagree_high.Q;
  cond[9] := disc_xv101.fault AND comm_ok;
  cond[10] := disc_xv201.fault AND comm_ok;
  cond[11] := (lvl101 < 15.0) AND comm_ok AND NOT ai101.fault;
  cond[12] := NOT LSL101_OK AND comm_ok;
  cond[13] := (lvl201 > 90.0) AND comm_ok AND NOT ai201.fault;
  cond[14] := NOT LSHH201_OK AND comm_ok;
  (* cond[15] (command rejected) is a one-scan pulse set below *)

  (* ---- modes and commands *)
  trip := (HMI_ALARMS AND trips_mask) <> 0;
  cond[15] := FALSE;

  IF c_manual THEN
    mode_auto := FALSE;  auto_run := FALSE;  HMI_MAN := 0;  HMI_RESULT := 1;
  ELSIF c_auto THEN
    mode_auto := TRUE;  HMI_MAN := 0;  HMI_RESULT := 1;
  END_IF;

  IF c_stop THEN
    auto_run := FALSE;  HMI_MAN := 0;
    IF c_start THEN HMI_RESULT := 8; ELSE HMI_RESULT := 1; END_IF;   (* 8: conflict, STOP wins *)
  ELSIF c_start THEN
    IF NOT mode_auto THEN
      HMI_RESULT := 2;  cond[15] := TRUE;           (* START refused: not in AUTO *)
    ELSIF trip THEN
      HMI_RESULT := 3;  cond[15] := TRUE;           (* START refused: trip latched *)
    ELSIF NOT (ES_OK AND comm_ok AND P101_OL_OK) THEN
      HMI_RESULT := 4;  cond[15] := TRUE;           (* START refused: permissive missing *)
    ELSE
      auto_run := TRUE;  HMI_RESULT := 1;
    END_IF;
  END_IF;

  IF c_consumer_on THEN consumer_enable := TRUE;  HMI_RESULT := 1; END_IF;
  IF c_consumer_off THEN consumer_enable := FALSE;  HMI_RESULT := 1; END_IF;
  IF c_ack THEN HMI_RESULT := 1; END_IF;

  (* manual output requests are only accepted in MANUAL *)
  IF mode_auto AND (HMI_MAN <> 0) THEN
    HMI_MAN := 0;  HMI_RESULT := 5;  cond[15] := TRUE;
  END_IF;

  (* setpoints: 5 % <= low, low + 10 % <= high <= 90 %; otherwise refused and restored *)
  new_low := UINT_TO_REAL(HMI_SP_LOW) / 10.0;
  new_high := UINT_TO_REAL(HMI_SP_HIGH) / 10.0;
  IF (new_low <> sp_low) OR (new_high <> sp_high) THEN
    IF (new_low >= 5.0) AND (new_high <= 90.0) AND (new_high - new_low >= 10.0) THEN
      sp_low := new_low;  sp_high := new_high;  HMI_RESULT := 1;
    ELSE
      HMI_SP_LOW := REAL_TO_UINT(sp_low * 10.0);  HMI_SP_HIGH := REAL_TO_UINT(sp_high * 10.0);
      HMI_RESULT := 6;  cond[15] := TRUE;
    END_IF;
  END_IF;

  (* ---- alarms *)
  w_act := 0;  w_unack := 0;  bit := 1;
  (* trips latch until RESET with the cause gone; warnings follow the cause; every new
     occurrence is unacknowledged until ACK *)
  FOR i := 0 TO 15 DO
    is_trip := (trips_mask AND bit) <> 0;
    IF cond[i] AND NOT al_prev[i] THEN
      al_active[i] := TRUE;  al_unack[i] := TRUE;
    END_IF;
    al_prev[i] := cond[i];
    IF is_trip THEN
      IF c_reset AND NOT cond[i] THEN al_active[i] := FALSE; END_IF;
    ELSE
      al_active[i] := cond[i];
    END_IF;
    IF c_ack THEN al_unack[i] := FALSE; END_IF;
    IF al_active[i] THEN w_act := w_act OR bit; END_IF;
    IF al_unack[i] THEN w_unack := w_unack OR bit; END_IF;
    bit := SHL(bit, 1);
  END_FOR;

  IF c_reset THEN
    IF (w_act AND trips_mask) <> 0 THEN
      HMI_RESULT := 7;                               (* RESET refused: a trip cause is still present *)
    ELSE
      HMI_RESULT := 1;  HMI_FIRST_OUT := 16#FFFF;
    END_IF;
  END_IF;

  (* first-out: index of the first trip latched since the last successful reset *)
  IF HMI_FIRST_OUT = 16#FFFF THEN
    first_out_set := FALSE;
    bit := 1;
    FOR i := 0 TO 8 DO
      IF NOT first_out_set AND ((w_act AND bit) <> 0) THEN
        HMI_FIRST_OUT := INT_TO_UINT(i);  first_out_set := TRUE;
      END_IF;
      bit := SHL(bit, 1);
    END_FOR;
  END_IF;

  HMI_ALARMS := w_act;
  HMI_UNACK := w_unack;
  trip := (w_act AND trips_mask) <> 0;
  IF trip THEN
    auto_run := FALSE;  HMI_MAN := 0;
  END_IF;
END_PROGRAM

PROGRAM PRG_Sequence
  (* GRAFCET G1: automatic transfer T-101 -> T-201 (docs/grafcet.md). Step flags are published as
     Boolean actions so that the other programs can read the active step. *)
  VAR_EXTERNAL
    auto_run : BOOL;
    lvl101 : REAL;
    lvl201 : REAL;
    sp_low : REAL;
    sp_high : REAL;
    P101_RUN_FB : BOOL;
    ZSO102 : BOOL;
    seq_idle : BOOL;
    seq_open_valve : BOOL;
    seq_transfer : BOOL;
    seq_stop_pump : BOOL;
    seq_close_valve : BOOL;
  END_VAR

  INITIAL_STEP S0_Stopped:
  END_STEP

  TRANSITION FROM S0_Stopped TO S1_Idle
    := auto_run;
  END_TRANSITION

  STEP S1_Idle:
    seq_idle(N);
  END_STEP

  TRANSITION FROM S1_Idle TO S2_OpenValve
    := auto_run AND (lvl201 <= sp_low) AND (lvl101 > 20.0);
  END_TRANSITION

  TRANSITION FROM S1_Idle TO S0_Stopped
    := NOT auto_run;
  END_TRANSITION

  STEP S2_OpenValve:
    seq_open_valve(N);
  END_STEP

  TRANSITION FROM S2_OpenValve TO S3_Transfer
    := auto_run AND ZSO102;
  END_TRANSITION

  TRANSITION FROM S2_OpenValve TO S5_CloseValve
    := NOT auto_run;
  END_TRANSITION

  STEP S3_Transfer:
    seq_transfer(N);
  END_STEP

  TRANSITION FROM S3_Transfer TO S4_StopPump
    := (NOT auto_run) OR (lvl201 >= sp_high) OR (lvl101 <= 15.0);
  END_TRANSITION

  STEP S4_StopPump:
    seq_stop_pump(N);
  END_STEP

  TRANSITION FROM S4_StopPump TO S5_CloseValve
    := (NOT P101_RUN_FB) AND (S4_StopPump.T >= T#1s);
  END_TRANSITION

  STEP S5_CloseValve:
    seq_close_valve(N);
  END_STEP

  (* XV-102 has an open limit switch only: "closed" = open switch lost AND the full stroke time (1 s)
     plus margin has elapsed (docs/findings.md F-2) *)
  TRANSITION FROM S5_CloseValve TO S1_Idle
    := (NOT ZSO102) AND (S5_CloseValve.T >= T#2s) AND auto_run;
  END_TRANSITION

  TRANSITION FROM S5_CloseValve TO S0_Stopped
    := (NOT ZSO102) AND (S5_CloseValve.T >= T#2s) AND NOT auto_run;
  END_TRANSITION
END_PROGRAM

PROGRAM PRG_Outputs
  VAR_EXTERNAL
    ES_OK : BOOL;
    P101_RUN_FB : BOOL;
    P101_OL_OK : BOOL;
    LSL101_OK : BOOL;
    LSHH201_OK : BOOL;
    ZSO101 : BOOL;
    ZSO102 : BOOL;
    ZSO201 : BOOL;
    P101_RUN : BOOL;
    XV101_OPEN : BOOL;
    XV102_OPEN : BOOL;
    XV201_OPEN : BOOL;
    HORN : BOOL;
    BEACON : BOOL;
    HMI_MAN : WORD;
    HMI_STATE : UINT;
    HMI_MODE : UINT;
    HMI_UNACK : WORD;
    HMI_ALARMS : WORD;
    HMI_LVL101 : UINT;
    HMI_LVL201 : UINT;
    HMI_OUTPUTS : WORD;
    HMI_INPUTS : WORD;
    HMI_INTERLOCKS : WORD;
    HMI_PLC_HB : UINT;
    HMI_P101_STARTS : UINT;
    HMI_P101_RUN_S : UINT;
    HMI_SP_ECHO_LOW : UINT;
    HMI_SP_ECHO_HIGH : UINT;
    lvl101 : REAL;
    lvl201 : REAL;
    sp_low : REAL;
    sp_high : REAL;
    mode_auto : BOOL;
    auto_run : BOOL;
    trip : BOOL;
    consumer_enable : BOOL;
    comm_ok : BOOL;
    cmd_p101 : BOOL;
    cmd_xv101 : BOOL;
    cmd_xv102 : BOOL;
    cmd_xv201 : BOOL;
    seq_idle : BOOL;
    seq_open_valve : BOOL;
    seq_transfer : BOOL;
    seq_stop_pump : BOOL;
    seq_close_valve : BOOL;
  END_VAR
  VAR
    il1, il2, il3, il4, il5, il6 : BOOL;
    req_p101, req_xv101, req_xv102, req_xv201 : BOOL;
    refill : BOOL;
    start_edge : R_TRIG;
    run_ms : UDINT;
    hb : UINT;
  END_VAR

  (* ---- interlocks: TRUE = output inhibited. Active in every mode; the HMI cannot bypass them. *)
  il1 := NOT LSL101_OK OR (lvl101 <= 8.0);               (* pump dry-run protection *)
  il2 := NOT ZSO102;                                      (* pump needs a confirmed open path *)
  il3 := NOT LSHH201_OK OR (lvl201 >= 95.0);             (* T-201 overflow protection *)
  il4 := lvl101 >= 95.0;                                  (* T-101 overflow protection *)
  il5 := NOT ES_OK;                                       (* emergency stop (also hardwired) *)
  il6 := lvl201 < 10.0;                                   (* consumer valve: do not drain T-201 *)

  (* ---- requests from the sequence (AUTO) or the operator (MANUAL) *)
  IF mode_auto THEN
    req_xv102 := seq_open_valve OR seq_transfer OR seq_stop_pump;
    req_p101 := seq_transfer;
    (* GRAFCET G2: T-101 refill with hysteresis 40 % / 80 % while the unit runs *)
    IF auto_run AND (lvl101 < 40.0) THEN refill := TRUE; END_IF;
    IF (NOT auto_run) OR (lvl101 >= 80.0) THEN refill := FALSE; END_IF;
    req_xv101 := refill;
    req_xv201 := auto_run AND consumer_enable;
  ELSE
    refill := FALSE;
    req_p101 := (HMI_MAN AND 16#0001) <> 0;
    req_xv101 := (HMI_MAN AND 16#0002) <> 0;
    req_xv102 := (HMI_MAN AND 16#0004) <> 0;
    req_xv201 := (HMI_MAN AND 16#0008) <> 0;
  END_IF;

  (* ---- arbitration: safe state (all de-energised) on any trip or without communication *)
  IF trip OR NOT comm_ok THEN
    cmd_p101 := FALSE;  cmd_xv101 := FALSE;  cmd_xv102 := FALSE;  cmd_xv201 := FALSE;
  ELSE
    cmd_xv102 := req_xv102 AND NOT il3 AND NOT il5;
    cmd_p101 := req_p101 AND NOT il1 AND NOT il2 AND NOT il3 AND NOT il5;
    cmd_xv101 := req_xv101 AND NOT il4 AND NOT il5;
    cmd_xv201 := req_xv201 AND NOT il6 AND NOT il5;
  END_IF;

  P101_RUN := cmd_p101;
  XV101_OPEN := cmd_xv101;
  XV102_OPEN := cmd_xv102;
  XV201_OPEN := cmd_xv201;
  HORN := HMI_UNACK <> 0;
  BEACON := trip;

  (* ---- statistics *)
  start_edge(CLK := P101_RUN_FB);
  IF start_edge.Q THEN HMI_P101_STARTS := HMI_P101_STARTS + 1; END_IF;
  IF P101_RUN_FB THEN run_ms := run_ms + 20; END_IF;      (* task interval 20 ms *)
  HMI_P101_RUN_S := UDINT_TO_UINT(run_ms / 1000);

  (* ---- status words for the HMI *)
  IF trip THEN HMI_STATE := 9;
  ELSIF seq_idle THEN HMI_STATE := 1;
  ELSIF seq_open_valve THEN HMI_STATE := 2;
  ELSIF seq_transfer THEN HMI_STATE := 3;
  ELSIF seq_stop_pump THEN HMI_STATE := 4;
  ELSIF seq_close_valve THEN HMI_STATE := 5;
  ELSE HMI_STATE := 0;
  END_IF;
  IF mode_auto THEN HMI_MODE := 1; ELSE HMI_MODE := 0; END_IF;
  IF auto_run THEN HMI_MODE := HMI_MODE + 2; END_IF;
  IF consumer_enable THEN HMI_MODE := HMI_MODE + 4; END_IF;
  IF comm_ok THEN HMI_MODE := HMI_MODE + 8; END_IF;
  HMI_LVL101 := REAL_TO_UINT(lvl101 * 10.0);
  HMI_LVL201 := REAL_TO_UINT(lvl201 * 10.0);
  HMI_SP_ECHO_LOW := REAL_TO_UINT(sp_low * 10.0);
  HMI_SP_ECHO_HIGH := REAL_TO_UINT(sp_high * 10.0);

  HMI_OUTPUTS := BOOL_TO_WORD(P101_RUN) OR SHL(BOOL_TO_WORD(XV101_OPEN), 1) OR SHL(BOOL_TO_WORD(XV102_OPEN), 2)
                 OR SHL(BOOL_TO_WORD(XV201_OPEN), 3) OR SHL(BOOL_TO_WORD(HORN), 4) OR SHL(BOOL_TO_WORD(BEACON), 5);
  HMI_INPUTS := BOOL_TO_WORD(ES_OK) OR SHL(BOOL_TO_WORD(P101_RUN_FB), 1) OR SHL(BOOL_TO_WORD(P101_OL_OK), 2)
                OR SHL(BOOL_TO_WORD(LSL101_OK), 3) OR SHL(BOOL_TO_WORD(LSHH201_OK), 4) OR SHL(BOOL_TO_WORD(ZSO101), 5)
                OR SHL(BOOL_TO_WORD(ZSO102), 6) OR SHL(BOOL_TO_WORD(ZSO201), 7);
  HMI_INTERLOCKS := BOOL_TO_WORD(il1) OR SHL(BOOL_TO_WORD(il2), 1) OR SHL(BOOL_TO_WORD(il3), 2)
                    OR SHL(BOOL_TO_WORD(il4), 3) OR SHL(BOOL_TO_WORD(il5), 4) OR SHL(BOOL_TO_WORD(il6), 5);
  hb := hb + 1;
  HMI_PLC_HB := hb;
END_PROGRAM

CONFIGURATION Config0
  RESOURCE Res0 ON PLC
    VAR_GLOBAL
      (* ---- remote I/O station, discrete inputs (Modbus 10001..10008) *)
      ES_OK       AT %IX100.0 : BOOL;   (* emergency stop chain healthy (NC) *)
      P101_RUN_FB AT %IX100.1 : BOOL;   (* pump contactor auxiliary contact *)
      P101_OL_OK  AT %IX100.2 : BOOL;   (* thermal overload relay healthy (NC) *)
      LSL101_OK   AT %IX100.3 : BOOL;   (* T-101 low-level switch: liquid present *)
      LSHH201_OK  AT %IX100.4 : BOOL;   (* T-201 high-high switch healthy (NC) *)
      ZSO101      AT %IX100.5 : BOOL;   (* XV-101 open limit switch *)
      ZSO102      AT %IX100.6 : BOOL;   (* XV-102 open limit switch *)
      ZSO201      AT %IX100.7 : BOOL;   (* XV-201 open limit switch *)
      (* ---- remote I/O station, input registers (Modbus 30001..30003) *)
      LT101_RAW    AT %IW100 : UINT;    (* LT-101 loop current in uA (4000..20000) *)
      LT201_RAW    AT %IW101 : UINT;    (* LT-201 loop current in uA *)
      IO_HEARTBEAT AT %IW102 : UINT;    (* incremented by the I/O station every 100 ms *)
      (* ---- remote I/O station, coils (Modbus 00001..00006) *)
      P101_RUN   AT %QX100.0 : BOOL;
      XV101_OPEN AT %QX100.1 : BOOL;
      XV102_OPEN AT %QX100.2 : BOOL;
      XV201_OPEN AT %QX100.3 : BOOL;
      HORN       AT %QX100.4 : BOOL;
      BEACON     AT %QX100.5 : BOOL;
      (* ---- HMI interface, OpenPLC Modbus server holding registers 1024.. *)
      HMI_CMD         AT %MW0 : WORD;   (* command bits, consumed every scan *)
      HMI_MAN         AT %MW1 : WORD;   (* manual output requests *)
      HMI_SP_LOW      AT %MW2 : UINT;   (* T-201 fill start, 0.1 % *)
      HMI_SP_HIGH     AT %MW3 : UINT;   (* T-201 fill stop, 0.1 % *)
      HMI_STATE       AT %MW10 : UINT;
      HMI_MODE        AT %MW11 : UINT;
      HMI_ALARMS      AT %MW12 : WORD;
      HMI_UNACK       AT %MW13 : WORD;
      HMI_LVL101      AT %MW14 : UINT;
      HMI_LVL201      AT %MW15 : UINT;
      HMI_OUTPUTS     AT %MW16 : WORD;
      HMI_INPUTS      AT %MW17 : WORD;
      HMI_INTERLOCKS  AT %MW18 : WORD;
      HMI_PLC_HB      AT %MW19 : UINT;
      HMI_RESULT      AT %MW20 : UINT;
      HMI_P101_STARTS AT %MW21 : UINT;
      HMI_P101_RUN_S  AT %MW22 : UINT;
      HMI_FIRST_OUT   AT %MW23 : UINT;
      HMI_SP_ECHO_LOW  AT %MW24 : UINT;
      HMI_SP_ECHO_HIGH AT %MW25 : UINT;
      (* ---- internal shared state *)
      lvl101, lvl201 : REAL;
      sp_low, sp_high : REAL;
      mode_auto, auto_run, trip, consumer_enable, comm_ok : BOOL;
      cmd_p101, cmd_xv101, cmd_xv102, cmd_xv201 : BOOL;
      seq_idle, seq_open_valve, seq_transfer, seq_stop_pump, seq_close_valve : BOOL;
    END_VAR
    TASK Main(INTERVAL := T#20ms, PRIORITY := 0);
    PROGRAM Supervision WITH Main : PRG_Supervision;
    PROGRAM Sequence WITH Main : PRG_Sequence;
    PROGRAM Outputs WITH Main : PRG_Outputs;
  END_RESOURCE
END_CONFIGURATION
