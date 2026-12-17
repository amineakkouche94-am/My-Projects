# GRAFCET, SFC and operating-state diagram

## G1: automatic transfer (PRG_Sequence, IEC 61131-3 SFC in textual form)

The sequence is written in the textual SFC language of IEC 61131-3 (INITIAL_STEP / STEP / TRANSITION) and
compiled by MatIEC like the ST code. The OpenPLC v3 web runtime has no headless graphical SFC editor, so the
chart below is the documentation view of the same steps and transitions (`plc/tt100.st`, lines of
PRG_Sequence); the step names and conditions are identical.

```mermaid
flowchart TD
    S0[["S0 STOPPED"]] -->|"auto_run"| S1["S1 IDLE"]
    S1 -->|"auto_run AND LT-201 <= SP_LOW AND LT-101 > 20 %"| S2["S2 OPEN VALVE<br/>action: request XV-102"]
    S1 -->|"NOT auto_run"| S0
    S2 -->|"auto_run AND ZSO-102"| S3["S3 TRANSFER<br/>action: request XV-102, P-101"]
    S2 -->|"NOT auto_run"| S5
    S3 -->|"NOT auto_run OR LT-201 >= SP_HIGH OR LT-101 <= 15 %"| S4["S4 STOP PUMP<br/>action: request XV-102 (pump off)"]
    S4 -->|"NOT P101_RUN_FB AND S4.T >= 1 s"| S5["S5 CLOSE VALVE<br/>action: none (XV-102 closes)"]
    S5 -->|"NOT ZSO-102 AND S5.T >= 2 s AND auto_run"| S1
    S5 -->|"NOT ZSO-102 AND S5.T >= 2 s AND NOT auto_run"| S0
```

GRAFCET reading (IEC 60848): steps S0..S5, S0 initial; actions are continuous (N qualifier) and only
*request* outputs; PRG_Outputs grants each request through the interlocks. Hence a trip or an interlock can
never be overridden by the sequence. `S5.T >= 2 s` is the full XV-102 stroke time (1 s) plus margin, because
XV-102 has only an open limit switch (finding F-2 in [findings.md](findings.md)).

Requests per step:

| Step | XV-102 | P-101 | Status %MW10 |
|---|---|---|---|
| S0 STOPPED | - | - | 0 |
| S1 IDLE | - | - | 1 |
| S2 OPEN VALVE | request | - | 2 |
| S3 TRANSFER | request | request | 3 |
| S4 STOP PUMP | request | - | 4 |
| S5 CLOSE VALVE | - | - | 5 |

## G2: refill of T-101 (PRG_Outputs, ST)

Two-point control with hysteresis while the unit runs in AUTO:

```
refill := SET when auto_run AND LT-101 < 40 %
          RESET when NOT auto_run OR LT-101 >= 80 %
XV-101 request = refill        (granted unless IL4 or IL5)
```

## Operating states and modes

```mermaid
stateDiagram-v2
    [*] --> MANUAL_STOPPED: power-up / restart (outputs off)
    MANUAL_STOPPED --> AUTO_STOPPED: AUTO
    AUTO_STOPPED --> MANUAL_STOPPED: MANUAL
    AUTO_STOPPED --> AUTO_RUNNING: START [permissives OK, no trip]
    AUTO_RUNNING --> AUTO_STOPPED: STOP (orderly: S4, S5, S0)
    AUTO_RUNNING --> MANUAL_STOPPED: MANUAL
    AUTO_RUNNING --> TRIPPED: trip condition
    AUTO_STOPPED --> TRIPPED: trip condition
    MANUAL_STOPPED --> TRIPPED: trip condition
    TRIPPED --> TRIPPED: RESET refused while a cause is present
    TRIPPED --> AUTO_STOPPED: cause repaired + RESET (mode kept)
    note right of TRIPPED
      all outputs de-energised, horn until ACK,
      first-out recorded, START refused (code 3)
    end note
```

MANUAL with operator outputs is a sub-state of MANUAL_STOPPED: outputs follow %MW1 through the interlocks.
After a trip the mode (AUTO or MANUAL) is kept but `auto_run` is cleared, so START is always needed.
