# Findings

Problems found while building and testing, how they were found, and what was done. Two are defects in the
project's own design (F-2, F-5), one is a defect in the OpenPLC runtime (F-1), the others concern the test
infrastructure. All were found by running the real runtime, not by review alone.

## F-1: OpenPLC accept race: two connections can end up served by one thread (upstream)

- **Symptom.** In the first live smoke test, the HMI-side client received two good answers from the PLC
  Modbus server, then an answer with the wrong transaction context ("request ask for id=1 but got id=0"), then
  nothing. Raw socket tests showed the same: answers stopped after the second request.
- **Evidence.** The runtime log of that run (`results/evidence/openplc_accept_race_first_observation.log`) prints
  `Server: Thread created for client ID: 7` twice and never a thread for client 5; the same happens on the
  interactive server. `scripts/repro_openplc_accept_race.py` reproduces it on demand
  (`results/evidence/accept_race_repro.txt`).
- **Root cause.** `webserver/core/server.cpp` (`startServer`) and `interactive_server.cpp` pass the address of
  a block-scoped stack array (`int arguments[2]`) to `pthread_create`. The accept loop polls every 100 ms; when
  two connections are pending in the same poll, the second `accept` overwrites the array before the first
  thread has copied it. Both threads then serve the second socket (each reading parts of the requests) and
  the first socket is never served. My connection probe (connect and close to see whether the port is up)
  followed at once by the real client was exactly that pattern.
- **Action.** Not patched (the runtime is used as published at the pinned commit). The rig keeps a quiet gap
  of 0.35 s after every connection it opens (`tools/runtime.py`, `ACCEPT_GAP_S`), longer than one accept poll,
  and keeps one persistent connection per client. A fix upstream would allocate the arguments per thread
  (heap or by value). In a plant, this matters when several SCADA/HMI clients reconnect at the same moment,
  for example after a network outage.

## F-2: the sequence returned to IDLE with XV-102 still 90 % open (own design, fixed)

- **Found by** the S01 timeline in the first complete run: STATE went from CLOSE_VALVE to IDLE one 100 ms
  sample after the close command, with the valve position at 0.9 (the samples were printed during the
  investigation; that run's files were overwritten by the rerun, so the numbers are recorded here).
- **Cause.** The transition S5 -> S1 used `NOT ZSO102`. XV-102 has only an *open* limit switch, which drops as
  soon as the valve leaves the fully open position. "Not open" was treated as "closed".
- **Fix.** S5 now also waits for the full stroke time plus margin (`S5_CloseValve.T >= T#2s`), and S01 checks
  that the valve position is 0.00 when IDLE and STOPPED are reported (checks S01.06 and S01.12). A discrepancy
  monitor already trips if XV-102 stays open (feedback without command for 3 s). On a real unit the better fix
  is a closed-position switch (ZSC-102).

## F-3: runtime log truncated after a kill (test infrastructure, fixed)

The runtime's stdout is block-buffered when redirected to a file, so the last lines (including the Modbus
master's reconnection message) were missing from `runtime.log`, and the S07 check "the master logged the
reconnection" failed. The rig now starts the runtime through `stdbuf -oL -eL`; the logs are complete even
after SIGKILL.

## F-4: checks evaluated before the recorder had the samples (test infrastructure, fixed)

Three checks (S01 shutdown gap, S06 pump stop, S07 station watchdog) failed intermittently although the
behaviour was correct: the condition was polled live and the 10 Hz timeline was searched immediately, before
the sample showing the event had been recorded. Every timeline analysis now runs after a short hold. Lesson:
the oracle has its own latency and must be designed like the system under test.

## F-5: ACK and CONSUMER_ON/OFF gave no result code (own design, fixed)

Found while writing the operator-command checks: ACK and the consumer commands changed state but left %MW20
untouched, so the HMI could not confirm them. They now return code 1.

## F-6: the OpenPLC Modbus master keeps stale inputs when the slave is lost (by design, handled)

`modbus_master.cpp` skips the input indices of a disconnected device, so the PLC program keeps seeing the last
values and has no quality bit. Without the heartbeat watchdog (alarm COMM) a frozen "pump running, valve
open" image would persist. The program suppresses field alarms while `comm_ok` is false and trips on COMM
instead; S07 checks detection within 1.5 s (measured 1.01 s).

## F-7: a welded contactor cannot be stopped by the PLC (process design, documented)

S17 confirms detection (P101_FEEDBACK trip about 2 s after STOP) and that the trip isolates the pump by closing
XV-102, but the motor keeps running dead-headed. A real design uses two contactors in series (or a contactor
plus a safe torque off drive) monitored by the E-stop circuit. Limitation L-4.

## F-8: a socket left open when the I/O station stopped (test infrastructure, fixed)

Running the unit tests with `python -X dev -W error::ResourceWarning` reported an unclosed server-side socket in
about one run out of three (`test_link_down_refuses_connections`). asyncio creates the transport of an accepted
connection in a separate task; when `ModbusTcpServer.stop()` ran in between, the connection was set up after the
server had already closed and was never closed. `stop()` now lets pending accepts finish before and after closing
the listener, closes every connection and waits for each transport to close; `StationThread` cancels the remaining
handlers and closes its event loop. The fix only touches shutdown. All 18 scenarios were run again with the final
code (`results/final_code_run/`): 18/18 scenarios and 136/136 checks pass, timings within one 0.1 s sample of the
first run. The strict test run then passed three times in a row.
