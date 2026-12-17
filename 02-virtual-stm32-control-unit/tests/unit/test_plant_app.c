/* test_plant_app.c -- virtual world (plant, sensor, fault injection, script) and the scheduler. */
#include <math.h>
#include <stdio.h>

#include "app.h"
#include "hal.h"
#include "hal_host.h"
#include "tinytest.h"
#include "vworld.h"

static vw_params_t params(void)
{
    vw_params_t p;
    vworld_default_params(&p);
    return p;
}

static void test_plant_step_matches_analytic_solution(void)
{
    const vw_params_t p = params();
    vworld_t w;
    vworld_init(&w, &p, NULL);
    double worst = 0.0;
    for (int k = 1; k <= 50000; k++) { /* 500 s at full power, 10 ms steps */
        vworld_advance(&w, 10u, 1.0f);
        if (k % 100 == 0) {
            const double t = (double)k * 0.01;
            const double exact = 25.0 + 30.0 * 2.5 * (1.0 - exp(-t / 100.0));
            const double err = fabs((double)w.temp_c - exact);
            worst = err > worst ? err : worst;
        }
    }
    CHECK(worst < 0.02); /* forward Euler + float32 accumulation */
    CHECK_NEAR(w.temp_c, 25.0 + 75.0 * (1.0 - exp(-5.0)), 0.02);
    CHECK(w.t_ms == 500000u);
}

static void test_plant_cools_to_ambient(void)
{
    vw_params_t p = params();
    p.initial_c = 80.0f;
    vworld_t w;
    vworld_init(&w, &p, NULL);
    for (int k = 0; k < 100000; k++) { /* 10 tau */
        vworld_advance(&w, 10u, 0.0f);
    }
    CHECK_NEAR(w.temp_c, 25.0, 0.01);
    CHECK_NEAR(w.temp_max_c, 80.0, 0.0);
}

static void test_raw_conversion_clamps(void)
{
    const vw_params_t p = params();
    CHECK(vworld_celsius_to_raw(&p, -100.0f) == 0u);
    CHECK(vworld_celsius_to_raw(&p, 500.0f) == 4095u);
    CHECK(vworld_celsius_to_raw(&p, 25.0f) == 931u); /* 0.75 V -> 930.68 -> 931 */
    CHECK(vworld_celsius_to_raw(&p, NAN) == 0u);
}

static const vw_event_t ev_faults[] = {
    {1000u, VW_EV_SENSOR, NULL, 0.0f, VW_SENSOR_OPEN},
    {2000u, VW_EV_SENSOR, NULL, 0.0f, VW_SENSOR_SHORT_VREF},
    {3000u, VW_EV_SENSOR, NULL, 0.0f, VW_SENSOR_STUCK},
    {4000u, VW_EV_SENSOR, NULL, 0.0f, VW_SENSOR_STALE},
    {5000u, VW_EV_SENSOR, NULL, 0.0f, VW_SENSOR_NORMAL},
    {6000u, VW_EV_HEATER, NULL, 0.0f, VW_HEATER_STUCK_ON},
    {7000u, VW_EV_HEATER, NULL, 0.0f, VW_HEATER_OPEN},
    {8000u, VW_EV_AMBIENT, NULL, 40.0f, 0},
    {9000u, VW_EV_CMD, "SP 50", 0.0f, 0},
};
static const vw_scenario_t sc_faults = {"t", "test", ev_faults, 9u, 10000u};

static void advance_to(vworld_t *w, uint32_t t_ms, float duty)
{
    while (w->t_ms < t_ms) {
        vworld_advance(w, 10u, duty);
    }
}

static void test_fault_injection_modes(void)
{
    const vw_params_t p = params();
    vworld_t w;
    uint16_t raw = 1234u;
    vworld_init(&w, &p, &sc_faults);
    advance_to(&w, 990u, 0.0f);
    CHECK(vworld_sample(&w, &raw) && raw == 931u);
    advance_to(&w, 1000u, 0.0f);
    CHECK(vworld_sample(&w, &raw) && raw == 0u);
    advance_to(&w, 2000u, 0.0f);
    CHECK(vworld_sample(&w, &raw) && raw == 4095u);
    advance_to(&w, 3000u, 1.0f);
    const uint16_t frozen = vworld_celsius_to_raw(&p, w.temp_c);
    advance_to(&w, 3900u, 1.0f); /* plant keeps heating, reading does not follow */
    CHECK(vworld_sample(&w, &raw) && raw == frozen);
    CHECK(vworld_celsius_to_raw(&p, w.temp_c) > frozen);
    advance_to(&w, 4000u, 0.0f);
    raw = 77u;
    CHECK(!vworld_sample(&w, &raw) && raw == 77u);
    advance_to(&w, 5000u, 0.0f);
    CHECK(vworld_sample(&w, &raw) && raw == vworld_celsius_to_raw(&p, w.temp_c));
    /* heater stuck on: heats with zero command */
    advance_to(&w, 6000u, 0.0f);
    const float t6 = w.temp_c;
    advance_to(&w, 7000u, 0.0f);
    CHECK(w.temp_c > t6 + 0.5f);
    /* heater open: no heating with full command */
    const float t7 = w.temp_c;
    advance_to(&w, 8000u, 1.0f);
    CHECK(w.temp_c < t7);
    CHECK_NEAR(w.ambient_c, 40.0, 0.0);
}

static void test_script_delivers_bytes_at_event_time(void)
{
    const vw_params_t p = params();
    vworld_t w;
    vworld_init(&w, &p, &sc_faults);
    advance_to(&w, 8990u, 0.0f);
    CHECK(vworld_getc(&w) == -1);
    advance_to(&w, 9000u, 0.0f);
    char got[8] = {0};
    for (int i = 0; i < 6; i++) {
        got[i] = (char)vworld_getc(&w);
    }
    CHECK(memcmp(got, "SP 50\n", 6u) == 0);
    CHECK(vworld_getc(&w) == -1);
    CHECK(!vworld_done(&w));
    advance_to(&w, 10000u, 0.0f);
    CHECK(vworld_done(&w));
}

static void test_script_overflow_counted(void)
{
    static const vw_event_t many[] = {
        {10u, VW_EV_CMD, "SP 45.00 SP 45.00 SP 45.00 SP 45.00 SP 45.00 SP 45.00 SP 45.00 SP 45.00", 0.0f, 0},
        {10u, VW_EV_CMD, "SP 45.00 SP 45.00 SP 45.00 SP 45.00 SP 45.00 SP 45.00 SP 45.00 SP 45.00", 0.0f, 0},
        {10u, VW_EV_CMD, "SP 45.00 SP 45.00 SP 45.00 SP 45.00 SP 45.00 SP 45.00 SP 45.00 SP 45.00", 0.0f, 0}};
    static const vw_scenario_t sc = {"o", "overflow", many, 3u, 100u};
    const vw_params_t p = params();
    vworld_t w;
    vworld_init(&w, &p, &sc);
    vworld_advance(&w, 10u, 0.0f);
    CHECK(w.s_count == VW_SCRIPT_MAX);
    CHECK(w.script_overflow == 3u * 72u - VW_SCRIPT_MAX); /* 71 characters + LF per command */
}

static void test_scenario_table_consistent(void)
{
    unsigned bad = 0u;
    for (uint32_t i = 0u; i < vw_scenario_count; i++) {
        const vw_scenario_t *s = &vw_scenarios[i];
        CHECK(vworld_find_scenario(s->name) == s);
        for (uint32_t k = 0u; k < s->n_events; k++) {
            if (k > 0u && s->events[k].t_ms < s->events[k - 1u].t_ms) {
                bad++; /* events must be sorted */
            }
            if (s->duration_ms != 0u && s->events[k].t_ms >= s->duration_ms) {
                bad++; /* every event happens before the end */
            }
        }
        for (uint32_t j = i + 1u; j < vw_scenario_count; j++) {
            if (strcmp(s->name, vw_scenarios[j].name) == 0) {
                bad++;
            }
        }
    }
    CHECK(bad == 0u);
    CHECK(vworld_find_scenario("nominal") != NULL);
    CHECK(vworld_find_scenario("nominalx") == NULL);
    CHECK(vworld_find_scenario("nomina") == NULL);
    CHECK(vworld_find_scenario("") == NULL);
}

/* ---- scheduler -------------------------------------------------------------------------------- */
static vworld_t W;
static app_t A;

static FILE *start_app(const char *scenario)
{
    const vw_params_t p = params();
    tcu_config_t c;
    tcu_config_default(&c);
    vworld_init(&W, &p, vworld_find_scenario(scenario));
    FILE *out = tmpfile();
    hal_host_attach(&W, out);
    hal_init();
    app_init(&A, &c);
    return out;
}

static int count_lines(FILE *f, const char *prefix)
{
    char line[256];
    int n = 0;
    rewind(f);
    while (fgets(line, sizeof line, f) != NULL) {
        if (strncmp(line, prefix, strlen(prefix)) == 0) {
            n++;
        }
    }
    return n;
}

static void test_scheduler_rates(void)
{
    FILE *out = start_app("nominal");
    for (int i = 0; i < 1000; i++) { /* 10 s */
        app_tick(&A, hal_wait_tick());
    }
    CHECK(A.stats.control_steps == 100u);
    CHECK(A.t_ms == 10000u);
    CHECK(A.stats.overruns == 0u);
    CHECK(count_lines(out, "$TCU,") == 10);
    CHECK(A.stats.frames_dropped == 0u);
    fclose(out);
}

static void test_scheduler_overrun_does_not_replay(void)
{
    FILE *out = start_app("nominal");
    app_tick(&A, 9u); /* 90 ms: no control boundary crossed */
    CHECK(A.stats.control_steps == 0u);
    app_tick(&A, 3u); /* crosses 100 ms once: one control step, 2 ticks counted as missed */
    CHECK(A.stats.control_steps == 1u);
    CHECK(A.stats.overruns == 10u);
    app_tick(&A, 25u); /* crosses 200 and 300 ms: still one control step */
    CHECK(A.stats.control_steps == 2u);
    CHECK(A.t_ms == 370u);
    app_tick(&A, 0u);
    CHECK(A.t_ms == 370u);
    fclose(out);
}

static void test_scheduler_pwm_follows_core(void)
{
    FILE *out = start_app("nominal");
    for (int i = 0; i < 200; i++) { /* START at 1 s, first RUN step at 1 s */
        app_tick(&A, hal_wait_tick());
    }
    CHECK(A.last.state == TCU_STATE_RUN);
    CHECK(hal_host_pwm_counts() == (uint32_t)(A.last.duty * 1000.0f + 0.5f));
    CHECK(hal_host_pwm_counts() > 0u);
    fclose(out);
}

static void test_protocol_scenario_counters(void)
{
    FILE *out = start_app("protocol");
    app_boot(&A, "protocol");
    while (!hal_should_stop()) {
        app_tick(&A, hal_wait_tick());
    }
    CHECK(A.stats.cmd_rx == 13u);
    CHECK(A.stats.cmd_bad == 4u);
    CHECK(A.stats.cmd_busy == 1u);
    CHECK_NEAR(A.last.setpoint_c, 33.0, 0.0); /* SP 30..33 executed, SP 34 refused (queue full) */
    CHECK(count_lines(out, "$EVT,0,BOOT,1.0.0,protocol*") == 1);
    fclose(out);
}

static void test_app_run_reports_fault_events(void)
{
    FILE *out = start_app("sensor_open");
    app_run(&A); /* until the scenario ends (300 s) */
    CHECK(W.t_ms == 300000u);
    CHECK(count_lines(out, "$EVT,150200,FAULT,01,01*") == 1); /* 3rd open sample, 200 ms after onset */
    CHECK(count_lines(out, "$EVT,150200,STATE,RUN,FAULT*") == 1);
    CHECK(count_lines(out, "$EVT,170000,CMD,RESET,REJ_ACTIVE*") == 1);
    CHECK(count_lines(out, "$EVT,190000,CMD,RESET,OK*") == 1);
    CHECK(count_lines(out, "$TCU,") == 300);
    fclose(out);
}

void suite_plant(void)
{
    tt_run("plant.step_matches_analytic_solution", test_plant_step_matches_analytic_solution);
    tt_run("plant.cools_to_ambient", test_plant_cools_to_ambient);
    tt_run("plant.raw_conversion_clamps", test_raw_conversion_clamps);
    tt_run("plant.fault_injection_modes", test_fault_injection_modes);
    tt_run("plant.script_delivers_bytes_at_event_time", test_script_delivers_bytes_at_event_time);
    tt_run("plant.script_overflow_counted", test_script_overflow_counted);
    tt_run("plant.scenario_table_consistent", test_scenario_table_consistent);
}

void suite_app(void)
{
    tt_run("app.scheduler_rates", test_scheduler_rates);
    tt_run("app.scheduler_overrun_does_not_replay", test_scheduler_overrun_does_not_replay);
    tt_run("app.scheduler_pwm_follows_core", test_scheduler_pwm_follows_core);
    tt_run("app.protocol_scenario_counters", test_protocol_scenario_counters);
    tt_run("app.run_reports_fault_events", test_app_run_reports_fault_events);
}
