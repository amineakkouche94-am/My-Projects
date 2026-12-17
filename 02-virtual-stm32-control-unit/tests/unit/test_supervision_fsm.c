/* test_supervision_fsm.c -- fault detection, latching, RESET rules, state machine and invariants. */
#include <math.h>
#include <stdlib.h>

#include "tcu.h"
#include "tinytest.h"
#include "vworld.h"

static tcu_t T;
static tcu_outputs_t O;
static vw_params_t P;

static uint16_t raw_for(float temp_c)
{
    return vworld_celsius_to_raw(&P, temp_c);
}

static void fresh_unit(void)
{
    tcu_config_t c;
    tcu_config_default(&c);
    vworld_default_params(&P);
    tcu_init(&T, &c);
}

static void step(uint16_t raw, bool fresh, tcu_cmd_type_t cmd, float value)
{
    tcu_inputs_t in;
    in.adc_raw = raw;
    in.sample_fresh = fresh;
    in.cmd.type = cmd;
    in.cmd.value = value;
    tcu_step(&T, &in, &O);
}

static void steps_at(float temp_c, int n)
{
    for (int i = 0; i < n; i++) {
        step(raw_for(temp_c), true, TCU_CMD_NONE, 0.0f);
    }
}

/* INIT -> IDLE -> RUN at 25 degC */
static void to_run(void)
{
    fresh_unit();
    steps_at(25.0f, 5);
    step(raw_for(25.0f), true, TCU_CMD_START, 0.0f);
}

/* ---- supervision -------------------------------------------------------------------------------- */
static void test_init_needs_five_valid_samples(void)
{
    fresh_unit();
    steps_at(25.0f, 4);
    CHECK(O.state == TCU_STATE_INIT);
    CHECK_NEAR(O.duty, 0.0, 0.0);
    steps_at(25.0f, 1);
    CHECK(O.state == TCU_STATE_IDLE);
    CHECK(O.events & TCU_EVT_STATE_CHANGED);
    CHECK(O.prev_state == TCU_STATE_INIT);
}

static void test_sensor_low_debounced(void)
{
    to_run();
    step(0u, true, TCU_CMD_NONE, 0.0f);
    step(0u, true, TCU_CMD_NONE, 0.0f);
    CHECK(O.state == TCU_STATE_RUN);
    CHECK(O.faults_latched == 0u);
    step(0u, true, TCU_CMD_NONE, 0.0f);
    CHECK(O.state == TCU_STATE_FAULT);
    CHECK(O.faults_active == TCU_FAULT_SENSOR_LOW);
    CHECK(O.faults_new == TCU_FAULT_SENSOR_LOW);
    CHECK(O.events & TCU_EVT_FAULT_LATCHED);
    CHECK_NEAR(O.duty, 0.0, 0.0);
    CHECK_NEAR(O.temp_raw_c, 25.0, 0.05); /* last valid temperature is held */
}

static void test_short_glitch_is_filtered(void)
{
    to_run();
    step(0u, true, TCU_CMD_NONE, 0.0f);
    step(0u, true, TCU_CMD_NONE, 0.0f);
    steps_at(25.0f, 1);
    step(0u, true, TCU_CMD_NONE, 0.0f);
    step(0u, true, TCU_CMD_NONE, 0.0f);
    CHECK(O.state == TCU_STATE_RUN);
    CHECK(O.faults_latched == 0u);
}

static void test_sensor_high_debounced(void)
{
    to_run();
    step(2301u, true, TCU_CMD_NONE, 0.0f);
    step(4095u, true, TCU_CMD_NONE, 0.0f);
    CHECK(O.state == TCU_STATE_RUN);
    step(4095u, true, TCU_CMD_NONE, 0.0f);
    CHECK(O.state == TCU_STATE_FAULT);
    CHECK(O.faults_latched == TCU_FAULT_SENSOR_HIGH);
}

static void test_window_edges_are_valid(void)
{
    to_run();
    for (int i = 0; i < 5; i++) {
        step(T.cfg.raw_min, true, TCU_CMD_NONE, 0.0f);
    }
    CHECK((O.faults_latched & (TCU_FAULT_SENSOR_LOW | TCU_FAULT_SENSOR_HIGH)) == 0u);
}

static void test_stale_after_more_than_five_periods(void)
{
    to_run();
    for (int i = 0; i < 5; i++) {
        step(0u, false, TCU_CMD_NONE, 0.0f);
    }
    CHECK(O.state == TCU_STATE_RUN);
    step(0u, false, TCU_CMD_NONE, 0.0f);
    CHECK(O.state == TCU_STATE_FAULT);
    CHECK(O.faults_latched == TCU_FAULT_STALE);
}

static void test_overtemp_and_reset_hysteresis(void)
{
    to_run();
    float temp = 25.0f;
    while (O.state != TCU_STATE_FAULT && temp < 100.0f) {
        temp += 0.1f; /* 1 K/s: plausible rate, so only the temperature limit can trip */
        steps_at(temp, 1);
    }
    CHECK(O.faults_latched == TCU_FAULT_OVERTEMP);
    CHECK(O.temp_filt_c >= 85.0f);
    CHECK(O.prev_state == TCU_STATE_WARNING); /* passed through WARNING on the way */
    steps_at(82.0f, 30);                      /* below the trip, above the reset threshold */
    step(raw_for(82.0f), true, TCU_CMD_RESET, 0.0f);
    CHECK(O.cmd_result == TCU_CMD_RESULT_REJ_ACTIVE);
    CHECK(O.state == TCU_STATE_FAULT);
    steps_at(78.0f, 30);
    step(raw_for(78.0f), true, TCU_CMD_RESET, 0.0f);
    CHECK(O.cmd_result == TCU_CMD_RESULT_OK);
    CHECK(O.state == TCU_STATE_IDLE);
    CHECK(O.faults_latched == 0u);
}

static void test_rate_limit(void)
{
    to_run();
    steps_at(29.0f, 1); /* +4 degC in one period: below the 5 degC limit */
    CHECK((O.faults_latched & TCU_FAULT_RATE) == 0u);
    fresh_unit();
    steps_at(30.0f, 6);
    steps_at(36.0f, 1);
    CHECK(O.faults_latched & TCU_FAULT_RATE);
    CHECK(O.state == TCU_STATE_FAULT);
}

static void test_no_response_detected(void)
{
    to_run();
    step(raw_for(25.0f), true, TCU_CMD_SETPOINT, 60.0f);
    int n = 0;
    while (O.state != TCU_STATE_FAULT && n < 1000) {
        steps_at(25.0f, 1); /* reading does not move although the heater is full on */
        n++;
    }
    CHECK(O.faults_latched == TCU_FAULT_NO_RESPONSE);
    CHECK(n >= 599 && n <= 601);
}

static void test_no_response_not_raised_when_temperature_rises(void)
{
    to_run();
    step(raw_for(25.0f), true, TCU_CMD_SETPOINT, 60.0f);
    float temp = 25.0f;
    for (int i = 0; i < 1500; i++) {
        temp += 0.004f; /* 0.4 K per 10 s: slower than the plant at full power, still > 2 K / 60 s */
        steps_at(temp, 1);
    }
    CHECK(O.faults_latched == 0u);
    CHECK(O.state == TCU_STATE_RUN);
}

static void test_reset_rules(void)
{
    fresh_unit();
    steps_at(25.0f, 5);
    step(raw_for(25.0f), true, TCU_CMD_RESET, 0.0f);
    CHECK(O.cmd_result == TCU_CMD_RESULT_REJ_STATE); /* not in FAULT */
    for (int i = 0; i < 3; i++) {
        step(0u, true, TCU_CMD_NONE, 0.0f);
    }
    step(0u, true, TCU_CMD_RESET, 0.0f);
    CHECK(O.cmd_result == TCU_CMD_RESULT_REJ_ACTIVE);
    step(raw_for(25.0f), true, TCU_CMD_RESET, 0.0f);
    CHECK(O.cmd_result == TCU_CMD_RESULT_OK);
    CHECK(O.state == TCU_STATE_IDLE);
    step(raw_for(25.0f), true, TCU_CMD_START, 0.0f);
    CHECK(O.state == TCU_STATE_RUN);
}

static void test_fault_latches_even_after_condition_clears(void)
{
    to_run();
    for (int i = 0; i < 3; i++) {
        step(4095u, true, TCU_CMD_NONE, 0.0f);
    }
    steps_at(25.0f, 50);
    CHECK(O.state == TCU_STATE_FAULT);
    CHECK(O.faults_active == 0u);
    CHECK(O.faults_latched == TCU_FAULT_SENSOR_HIGH);
    CHECK_NEAR(O.duty, 0.0, 0.0);
}

/* Regression: after an invalid or missing sample the rate check restarts, so the plant's change
 * during a sensor outage is not reported as an implausible jump (found by the sensor_open scenario). */
static void test_rate_check_restarts_after_outage(void)
{
    fresh_unit();
    steps_at(45.0f, 6);
    step(raw_for(45.0f), true, TCU_CMD_START, 0.0f);
    for (int i = 0; i < 3; i++) {
        step(0u, true, TCU_CMD_NONE, 0.0f); /* open sensor */
    }
    steps_at(39.0f, 1); /* plant cooled 6 K meanwhile */
    CHECK(O.faults_latched == TCU_FAULT_SENSOR_LOW);
    fresh_unit();
    steps_at(45.0f, 20);
    step(0u, false, TCU_CMD_NONE, 0.0f); /* one missing conversion */
    steps_at(39.0f, 1);
    CHECK(O.faults_latched == 0u);
    steps_at(45.0f, 1); /* consecutive valid samples 6 K apart: still detected */
    CHECK(O.faults_latched == TCU_FAULT_RATE);
}

/* Regression: a fault detected in the same step as RESET must not be erased by that RESET. */
static void test_reset_refused_when_fault_detected_in_same_step(void)
{
    to_run();
    for (int i = 0; i < 3; i++) {
        step(0u, true, TCU_CMD_NONE, 0.0f);
    }
    steps_at(25.0f, 2);                              /* sensor back, SENSOR_LOW condition gone */
    step(raw_for(40.0f), true, TCU_CMD_RESET, 0.0f); /* +15 K jump in the RESET step */
    CHECK(O.cmd_result == TCU_CMD_RESULT_REJ_ACTIVE);
    CHECK(O.state == TCU_STATE_FAULT);
    CHECK(O.faults_latched == (TCU_FAULT_SENSOR_LOW | TCU_FAULT_RATE));
    CHECK(O.faults_new == TCU_FAULT_RATE);
}

/* ---- state machine and commands ------------------------------------------------------------------ */
static void test_start_stop(void)
{
    fresh_unit();
    step(raw_for(25.0f), true, TCU_CMD_START, 0.0f);
    CHECK(O.cmd_result == TCU_CMD_RESULT_REJ_STATE); /* still INIT */
    steps_at(25.0f, 5);
    step(raw_for(25.0f), true, TCU_CMD_START, 0.0f);
    CHECK(O.cmd_result == TCU_CMD_RESULT_OK);
    CHECK(O.state == TCU_STATE_RUN);
    CHECK(O.duty > 0.0f);
    step(raw_for(25.0f), true, TCU_CMD_START, 0.0f);
    CHECK(O.cmd_result == TCU_CMD_RESULT_REJ_STATE);
    step(raw_for(25.0f), true, TCU_CMD_STOP, 0.0f);
    CHECK(O.state == TCU_STATE_IDLE);
    CHECK_NEAR(O.duty, 0.0, 0.0);
    CHECK_NEAR(T.pi.integ, 0.0, 0.0);
    step(raw_for(25.0f), true, TCU_CMD_STOP, 0.0f);
    CHECK(O.cmd_result == TCU_CMD_RESULT_OK);
    CHECK(O.state == TCU_STATE_IDLE);
    step(raw_for(25.0f), true, TCU_CMD_STATUS, 0.0f);
    CHECK(O.cmd_result == TCU_CMD_RESULT_OK);
    CHECK(O.cmd_type == TCU_CMD_STATUS);
}

static void test_start_rejected_in_fault(void)
{
    to_run();
    for (int i = 0; i < 6; i++) {
        step(0u, false, TCU_CMD_NONE, 0.0f);
    }
    step(0u, false, TCU_CMD_START, 0.0f);
    CHECK(O.cmd_result == TCU_CMD_RESULT_REJ_STATE);
    CHECK(O.state == TCU_STATE_FAULT);
}

static void test_warning_hysteresis_and_duty_limit(void)
{
    to_run();
    step(raw_for(25.0f), true, TCU_CMD_SETPOINT, 65.0f);
    float temp = 25.0f;
    while (O.state == TCU_STATE_RUN && temp < 75.0f) {
        temp += 0.05f;
        steps_at(temp, 1);
    }
    CHECK(O.state == TCU_STATE_WARNING);
    CHECK(O.temp_filt_c >= 70.0f);
    CHECK(O.duty <= 0.3f + 1e-6f);
    steps_at(69.0f, 40); /* between warn_off and warn_on: stays in WARNING */
    CHECK(O.state == TCU_STATE_WARNING);
    steps_at(66.0f, 40);
    CHECK(O.state == TCU_STATE_RUN);
    step(raw_for(66.0f), true, TCU_CMD_STOP, 0.0f);
    CHECK(O.state == TCU_STATE_IDLE);
}

static void test_warning_entered_and_stopped(void)
{
    to_run();
    float temp = 25.0f;
    while (O.state != TCU_STATE_WARNING && temp < 80.0f) {
        temp += 0.04f;
        steps_at(temp, 1);
    }
    step(raw_for(temp), true, TCU_CMD_STOP, 0.0f);
    CHECK(O.state == TCU_STATE_IDLE);
    CHECK_NEAR(O.duty, 0.0, 0.0);
}

static void test_setpoint_limits(void)
{
    to_run();
    step(raw_for(25.0f), true, TCU_CMD_SETPOINT, 20.0f);
    CHECK(O.cmd_result == TCU_CMD_RESULT_OK);
    step(raw_for(25.0f), true, TCU_CMD_SETPOINT, 65.0f);
    CHECK(O.cmd_result == TCU_CMD_RESULT_OK);
    CHECK_NEAR(O.setpoint_c, 65.0, 0.0);
    step(raw_for(25.0f), true, TCU_CMD_SETPOINT, 65.01f);
    CHECK(O.cmd_result == TCU_CMD_RESULT_REJ_RANGE);
    step(raw_for(25.0f), true, TCU_CMD_SETPOINT, 19.99f);
    CHECK(O.cmd_result == TCU_CMD_RESULT_REJ_RANGE);
    step(raw_for(25.0f), true, TCU_CMD_SETPOINT, NAN);
    CHECK(O.cmd_result == TCU_CMD_RESULT_REJ_RANGE);
    step(raw_for(25.0f), true, TCU_CMD_SETPOINT, INFINITY);
    CHECK(O.cmd_result == TCU_CMD_RESULT_REJ_RANGE);
    CHECK_NEAR(O.setpoint_c, 65.0, 0.0); /* unchanged by rejected commands */
    CHECK(O.events & TCU_EVT_COMMAND);
}

static void test_no_command_no_event(void)
{
    to_run();
    steps_at(25.0f, 1);
    CHECK(O.cmd_result == TCU_CMD_RESULT_NONE);
    CHECK((O.events & TCU_EVT_COMMAND) == 0u);
    CHECK(O.events == 0u);
}

/* Random inputs (fixed-seed LCG) over 200 000 steps: the safety invariants hold in every step. */
static uint32_t lcg(uint32_t *s)
{
    *s = *s * 1664525u + 1013904223u;
    return *s >> 8;
}

static void test_random_invariants(void)
{
    fresh_unit();
    uint32_t seed = 2026u;
    float temp = 25.0f;
    unsigned violations = 0u;
    unsigned states_seen = 0u;
    for (int i = 0; i < 200000; i++) {
        const uint32_t r = lcg(&seed);
        temp += ((float)(r % 2001u) - 1000.0f) / 4000.0f;
        temp = tcu_clampf(temp, -60.0f, 140.0f);
        uint16_t raw = raw_for(temp);
        if (r % 997u == 0u) {
            raw = (uint16_t)(r % 4096u);
        }
        const bool fresh = (r % 101u) != 0u;
        tcu_cmd_type_t cmd = TCU_CMD_NONE;
        float value = 0.0f;
        switch (lcg(&seed) % 40u) {
        case 0u:
            cmd = TCU_CMD_START;
            break;
        case 1u:
            cmd = TCU_CMD_STOP;
            break;
        case 2u:
            cmd = TCU_CMD_RESET;
            break;
        case 3u:
            cmd = TCU_CMD_SETPOINT;
            value = (float)(lcg(&seed) % 900u) / 10.0f;
            break;
        default:
            break;
        }
        step(raw, fresh, cmd, value);
        states_seen |= 1u << (unsigned)O.state;
        const bool active_state = O.state == TCU_STATE_RUN || O.state == TCU_STATE_WARNING;
        if (!(O.duty >= 0.0f && O.duty <= 1.0f)) {
            violations++;
        }
        if (!active_state && (O.duty > 0.0f || O.duty < 0.0f)) { /* exactly zero outside RUN/WARNING */
            violations++;
        }
        if (O.state == TCU_STATE_WARNING && O.duty > 0.3f) {
            violations++;
        }
        if ((O.state == TCU_STATE_FAULT) != (O.faults_latched != 0u)) {
            violations++;
        }
        if ((O.faults_active & ~O.faults_latched) != 0u) {
            violations++;
        }
        if (O.setpoint_c < 20.0f || O.setpoint_c > 65.0f) {
            violations++;
        }
        if (violations != 0u && getenv("TT_DEBUG") != NULL) {
            printf("step %d state %d duty %g latched %x active %x sp %g\n", i, (int)O.state, (double)O.duty,
                   (unsigned)O.faults_latched, (unsigned)O.faults_active, (double)O.setpoint_c);
            break;
        }
    }
    CHECK(violations == 0u);
    CHECK(states_seen == 0x1Fu); /* all five states visited */
}

/* ---- configuration and identity ------------------------------------------------------------------ */
static void test_config_validation(void)
{
    tcu_config_t c;
    tcu_config_default(&c);
    CHECK(tcu_config_validate(&c) == 0u);
    tcu_config_t b = c;
    b.adc_full_scale = 0u;
    CHECK(tcu_config_validate(&b) & TCU_CFG_ERR_SENSOR);
    b = c;
    b.sensor_slope_v_per_c = 0.0f;
    CHECK(tcu_config_validate(&b) & TCU_CFG_ERR_SENSOR);
    b = c;
    b.raw_min = 3000u;
    CHECK(tcu_config_validate(&b) & TCU_CFG_ERR_WINDOW);
    b = c;
    b.raw_max = 5000u;
    CHECK(tcu_config_validate(&b) & TCU_CFG_ERR_WINDOW);
    b = c;
    b.filter_alpha = 0.0f;
    CHECK(tcu_config_validate(&b) & TCU_CFG_ERR_FILTER);
    b = c;
    b.filter_alpha = NAN;
    CHECK(tcu_config_validate(&b) & TCU_CFG_ERR_FILTER);
    b = c;
    b.kp = -1.0f;
    CHECK(tcu_config_validate(&b) & TCU_CFG_ERR_GAINS);
    b = c;
    b.control_period_s = 0.0f;
    CHECK(tcu_config_validate(&b) & TCU_CFG_ERR_GAINS);
    b = c;
    b.setpoint_max_c = 69.0f; /* not below warn_off */
    CHECK(tcu_config_validate(&b) & TCU_CFG_ERR_LIMITS);
    b = c;
    b.trip_reset_c = 90.0f;
    CHECK(tcu_config_validate(&b) & TCU_CFG_ERR_LIMITS);
    b = c;
    b.warn_duty_limit = 1.5f;
    CHECK(tcu_config_validate(&b) & TCU_CFG_ERR_LIMITS);
    b = c;
    b.range_debounce = 0u;
    CHECK(tcu_config_validate(&b) & TCU_CFG_ERR_COUNTS);
}

static void test_identity(void)
{
    CHECK_STR(tcu_api_version(), "1.0.0");
    CHECK(TCU_API_VERSION_MAJOR == 1 && TCU_API_VERSION_MINOR == 0 && TCU_API_VERSION_PATCH == 0);
    CHECK_STR(tcu_state_name(TCU_STATE_INIT), "INIT");
    CHECK_STR(tcu_state_name(TCU_STATE_IDLE), "IDLE");
    CHECK_STR(tcu_state_name(TCU_STATE_RUN), "RUN");
    CHECK_STR(tcu_state_name(TCU_STATE_WARNING), "WARN");
    CHECK_STR(tcu_state_name(TCU_STATE_FAULT), "FAULT");
    CHECK_STR(tcu_state_name((tcu_state_t)42), "?");
}

void suite_supervision(void)
{
    tt_run("supervision.init_needs_five_valid_samples", test_init_needs_five_valid_samples);
    tt_run("supervision.sensor_low_debounced", test_sensor_low_debounced);
    tt_run("supervision.short_glitch_is_filtered", test_short_glitch_is_filtered);
    tt_run("supervision.sensor_high_debounced", test_sensor_high_debounced);
    tt_run("supervision.window_edges_are_valid", test_window_edges_are_valid);
    tt_run("supervision.stale_after_more_than_five_periods", test_stale_after_more_than_five_periods);
    tt_run("supervision.overtemp_and_reset_hysteresis", test_overtemp_and_reset_hysteresis);
    tt_run("supervision.rate_limit", test_rate_limit);
    tt_run("supervision.no_response_detected", test_no_response_detected);
    tt_run("supervision.no_response_not_raised_when_temperature_rises",
           test_no_response_not_raised_when_temperature_rises);
    tt_run("supervision.reset_rules", test_reset_rules);
    tt_run("supervision.fault_latches_even_after_condition_clears", test_fault_latches_even_after_condition_clears);
    tt_run("supervision.rate_check_restarts_after_outage", test_rate_check_restarts_after_outage);
    tt_run("supervision.reset_refused_when_fault_detected_in_same_step",
           test_reset_refused_when_fault_detected_in_same_step);
}

void suite_fsm(void)
{
    tt_run("fsm.start_stop", test_start_stop);
    tt_run("fsm.start_rejected_in_fault", test_start_rejected_in_fault);
    tt_run("fsm.warning_hysteresis_and_duty_limit", test_warning_hysteresis_and_duty_limit);
    tt_run("fsm.warning_entered_and_stopped", test_warning_entered_and_stopped);
    tt_run("fsm.setpoint_limits", test_setpoint_limits);
    tt_run("fsm.no_command_no_event", test_no_command_no_event);
    tt_run("fsm.random_invariants", test_random_invariants);
    tt_run("fsm.config_validation", test_config_validation);
    tt_run("fsm.identity", test_identity);
}
