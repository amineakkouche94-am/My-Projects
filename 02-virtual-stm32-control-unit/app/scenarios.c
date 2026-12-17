/* scenarios.c -- scripted test scenarios (operator commands + fault injection), shared by the host
 * simulation and the QEMU image. Times in ms after boot. Expected outcomes are checked by
 * tests/test_scenarios.py from the UART output; they are written next to each scenario here. */
#include "vworld.h"

#define CMD(t, s)                                                                                                      \
    {                                                                                                                  \
        (t), VW_EV_CMD, (s), 0.0f, 0                                                                                   \
    }
#define AMB(t, v)                                                                                                      \
    {                                                                                                                  \
        (t), VW_EV_AMBIENT, 0, (v), 0                                                                                  \
    }
#define SENSOR(t, m)                                                                                                   \
    {                                                                                                                  \
        (t), VW_EV_SENSOR, 0, 0.0f, (m)                                                                                \
    }
#define HEATER(t, m)                                                                                                   \
    {                                                                                                                  \
        (t), VW_EV_HEATER, 0, 0.0f, (m)                                                                                \
    }
#define N(a) ((uint32_t)(sizeof(a) / sizeof((a)[0])))

/* Step 25 -> 45 degC, then 45 -> 55 degC, then STOP. Expect: no fault, settling, no overshoot. */
static const vw_event_t ev_nominal[] = {CMD(1000u, "START"), CMD(250000u, "SP 55"), CMD(450000u, "STOP")};

/* Ambient step +10 K at 250 s while regulating at 45 degC. Expect: recovery within the band. */
static const vw_event_t ev_disturbance[] = {CMD(1000u, "START"), AMB(250000u, 35.0f)};

/* Sensor line open at 150 s. Expect SENSOR_LOW after 3 samples, RESET refused while open,
 * accepted after repair, restart possible. */
static const vw_event_t ev_sensor_open[] = {CMD(1000u, "START"),   SENSOR(150000u, VW_SENSOR_OPEN),
                                            CMD(170000u, "RESET"), SENSOR(180000u, VW_SENSOR_NORMAL),
                                            CMD(190000u, "RESET"), CMD(200000u, "START")};

/* Sensor shorted to Vref at 30 s. Expect SENSOR_HIGH after 3 samples. */
static const vw_event_t ev_sensor_short[] = {CMD(1000u, "START"), SENSOR(30000u, VW_SENSOR_SHORT_VREF)};

/* Sensor output frozen at ambient just after START with SP 60. Expect NO_RESPONSE after 60 s of
 * saturated output while the reading does not rise. */
static const vw_event_t ev_sensor_stuck[] = {CMD(1000u, "SP 60"), CMD(2000u, "START"), SENSOR(2500u, VW_SENSOR_STUCK)};

/* Conversions stop at 30 s. Expect STALE after more than 5 periods without a fresh sample. */
static const vw_event_t ev_sensor_stale[] = {CMD(1000u, "START"), SENSOR(30000u, VW_SENSOR_STALE)};

/* Heater switch shorted at 100 s. Expect WARNING at 70 degC, OVERTEMP fault at 85 degC, RESET
 * refused while hot: software alone cannot remove power from a shorted switch. */
static const vw_event_t ev_heater_stuck_on[] = {CMD(1000u, "START"), HEATER(100000u, VW_HEATER_STUCK_ON),
                                                CMD(350000u, "RESET")};

/* Heater element open just after START. Expect integrator to reach saturation, then NO_RESPONSE. */
static const vw_event_t ev_heater_open[] = {CMD(1000u, "START"), HEATER(2000u, VW_HEATER_OPEN)};

/* External heat source (ambient 80 degC) from 100 s to 300 s. Expect RUN -> WARNING -> RUN, no fault. */
static const vw_event_t ev_warning_recover[] = {CMD(1000u, "START"), AMB(100000u, 80.0f), AMB(300000u, 25.0f)};

/* Command protocol: unknown, malformed, out-of-range, wrong-state, over-long and queue overflow. */
static const vw_event_t ev_protocol[] = {CMD(1000u, "STATUS"),
                                         CMD(2000u, "FOO"),
                                         CMD(3000u, "SP"),
                                         CMD(4000u, "SP 70"),
                                         CMD(5000u, "SP 19.9"),
                                         CMD(6000u, "SP 4x"),
                                         CMD(7000u, "RESET"),
                                         CMD(8000u, "start"),
                                         CMD(9000u, "START"),
                                         CMD(10000u, "SP 52.25"),
                                         CMD(11000u, "SP 45.000000000000000000000000000000"),
                                         CMD(12000u, "STOP"),
                                         CMD(13000u, "STOP"),
                                         CMD(14000u, "SP 30"),
                                         CMD(14000u, "SP 31"),
                                         CMD(14000u, "SP 32"),
                                         CMD(14000u, "SP 33"),
                                         CMD(14000u, "SP 34")};

const vw_scenario_t vw_scenarios[] = {
    {"nominal", "setpoint steps 45 then 55 degC, then STOP", ev_nominal, N(ev_nominal), 480000u},
    {"disturbance", "ambient +10 K step at 250 s", ev_disturbance, N(ev_disturbance), 500000u},
    {"sensor_open", "sensor open at 150 s, repair, RESET, restart", ev_sensor_open, N(ev_sensor_open), 300000u},
    {"sensor_short", "sensor shorted to Vref at 30 s", ev_sensor_short, N(ev_sensor_short), 60000u},
    {"sensor_stuck", "sensor frozen at ambient after START, SP 60", ev_sensor_stuck, N(ev_sensor_stuck), 200000u},
    {"sensor_stale", "conversions stop at 30 s", ev_sensor_stale, N(ev_sensor_stale), 60000u},
    {"heater_stuck_on", "heater switch shorted at 100 s", ev_heater_stuck_on, N(ev_heater_stuck_on), 400000u},
    {"heater_open", "heater element open after START", ev_heater_open, N(ev_heater_open), 200000u},
    {"warning_recover", "ambient 80 degC from 100 s to 300 s", ev_warning_recover, N(ev_warning_recover), 500000u},
    {"protocol", "command parser and queue checks", ev_protocol, N(ev_protocol), 20000u},
    {"interactive", "no script: commands from the UART only, runs until stopped", 0, 0u, 0u},
};
const uint32_t vw_scenario_count = N(vw_scenarios);
