/* test_signal_pi.c -- conversion, filter, clamp and PI controller. */
#include "tcu.h"
#include "tinytest.h"
#include "vworld.h"

static tcu_config_t cfg(void)
{
    tcu_config_t c;
    tcu_config_default(&c);
    return c;
}

static void test_adc_to_volts_endpoints(void)
{
    const tcu_config_t c = cfg();
    CHECK_NEAR(tcu_adc_to_volts(&c, 0u), 0.0, 1e-7);
    CHECK_NEAR(tcu_adc_to_volts(&c, 4095u), 3.3, 1e-6);
    CHECK_NEAR(tcu_adc_to_volts(&c, 2048u), 2048.0 * 3.3 / 4095.0, 1e-6);
}

static void test_celsius_transfer_function(void)
{
    const tcu_config_t c = cfg();
    CHECK_NEAR(tcu_volts_to_celsius(&c, 0.5f), 0.0, 1e-5);
    CHECK_NEAR(tcu_volts_to_celsius(&c, 0.75f), 25.0, 1e-4);
    CHECK_NEAR(tcu_volts_to_celsius(&c, 1.75f), 125.0, 1e-4);
    CHECK_NEAR(tcu_volts_to_celsius(&c, 0.1f), -40.0, 1e-4);
    /* one LSB = 3.3 / 4095 V = 0.806 mV = 0.0806 degC */
    CHECK_NEAR(tcu_adc_to_celsius(&c, 1001u) - tcu_adc_to_celsius(&c, 1000u), 0.0805861, 1e-5);
}

static void test_round_trip_within_half_lsb(void)
{
    const tcu_config_t c = cfg();
    vw_params_t p;
    vworld_default_params(&p);
    double worst = 0.0;
    for (int i = 0; i <= 450; i++) {
        const float t = -40.0f + 0.37f * (float)i;
        const float back = tcu_adc_to_celsius(&c, vworld_celsius_to_raw(&p, t));
        const double err = (double)(back - t);
        worst = (err > worst) ? err : (-err > worst ? -err : worst);
    }
    CHECK(worst <= 0.0403 + 1e-4); /* half an LSB plus float rounding */
    CHECK(worst > 0.0);
}

static void test_raw_window_temperatures(void)
{
    const tcu_config_t c = cfg();
    CHECK_NEAR(tcu_adc_to_celsius(&c, c.raw_min), -41.94, 0.01);
    CHECK_NEAR(tcu_adc_to_celsius(&c, c.raw_max), 135.35, 0.01);
}

static void test_ema_step_response(void)
{
    float y = 0.0f;
    for (int n = 1; n <= 20; n++) {
        y = tcu_ema(y, 1.0f, 0.3f);
        double expect = 1.0;
        for (int k = 0; k < n; k++) {
            expect *= 0.7;
        }
        CHECK_NEAR(y, 1.0 - expect, 1e-6);
    }
    CHECK_NEAR(tcu_ema(3.0f, 7.0f, 1.0f), 7.0, 0.0);
    CHECK_NEAR(tcu_ema(3.0f, 3.0f, 0.3f), 3.0, 0.0);
}

static void test_clamp(void)
{
    CHECK_NEAR(tcu_clampf(-1.0f, 0.0f, 1.0f), 0.0, 0.0);
    CHECK_NEAR(tcu_clampf(2.0f, 0.0f, 1.0f), 1.0, 0.0);
    CHECK_NEAR(tcu_clampf(0.25f, 0.0f, 1.0f), 0.25, 0.0);
}

static void test_pi_proportional_only(void)
{
    tcu_pi_t pi;
    tcu_pi_reset(&pi);
    bool sat = true;
    CHECK_NEAR(tcu_pi_update(&pi, 0.1f, 0.0f, 0.1f, 4.0f, 0.0f, 1.0f, &sat), 0.4, 1e-6);
    CHECK(!sat);
    CHECK_NEAR(pi.integ, 0.0, 0.0);
}

static void test_pi_integral_accumulates(void)
{
    tcu_pi_t pi;
    tcu_pi_reset(&pi);
    float u = 0.0f;
    for (int k = 1; k <= 9; k++) {
        u = tcu_pi_update(&pi, 0.0f, 0.5f, 0.1f, 2.0f, 0.0f, 1.0f, NULL);
        CHECK_NEAR(pi.integ, 0.1 * k, 1e-6); /* ki * ts * e = 0.1 per step */
        CHECK_NEAR(u, 0.1 * k, 1e-6);
    }
    /* 10th step: the candidate output reaches the limit (1.0 >= u_max), so the output is the limit
     * and the integral keeps its previous value instead of growing further */
    bool sat = false;
    u = tcu_pi_update(&pi, 0.0f, 0.5f, 0.1f, 2.0f, 0.0f, 1.0f, &sat);
    CHECK_NEAR(u, 1.0, 0.0);
    CHECK(sat);
    CHECK_NEAR(pi.integ, 0.9, 1e-6);
}

static void test_pi_anti_windup_upper(void)
{
    tcu_pi_t pi;
    tcu_pi_reset(&pi);
    bool sat = false;
    for (int k = 0; k < 1000; k++) {
        const float u = tcu_pi_update(&pi, 0.05f, 0.01f, 0.1f, 30.0f, 0.0f, 1.0f, &sat);
        CHECK_NEAR(u, 1.0, 0.0);
        CHECK(sat);
    }
    /* kp * e = 1.5 saturates from the first step: the integral never starts */
    CHECK_NEAR(pi.integ, 0.0, 0.0);
    /* error reverses: the output leaves the limit at once (a free integrator would hold
     * 1000 * 0.01 * 0.1 * 30 = 30 units and need hundreds of steps) */
    const float u = tcu_pi_update(&pi, 0.05f, 0.01f, 0.1f, -2.0f, 0.0f, 1.0f, &sat);
    CHECK(u < 1.0f);
    CHECK(!sat);
}

static void test_pi_integral_bounded_by_limits(void)
{
    tcu_pi_t pi;
    tcu_pi_reset(&pi);
    /* small kp: the integral grows until kp*e + integral reaches the limit, then freezes there.
     * kp*e = 0.005 and ki*ts*e = 0.005, so it stops in [0.3 - 0.010, 0.3 - 0.005). */
    float u = 0.0f;
    for (int k = 0; k < 5000; k++) {
        u = tcu_pi_update(&pi, 0.001f, 0.01f, 0.1f, 5.0f, 0.0f, 0.3f, NULL);
        CHECK(pi.integ <= 0.3f);
    }
    CHECK(pi.integ >= 0.2899f && pi.integ < 0.295f);
    CHECK_NEAR(u, 0.3f, 0.0);
}

static void test_pi_anti_windup_lower(void)
{
    tcu_pi_t pi;
    pi.integ = 0.2f;
    bool sat = true;
    for (int k = 0; k < 100; k++) {
        CHECK_NEAR(tcu_pi_update(&pi, 0.05f, 0.01f, 0.1f, -50.0f, 0.0f, 1.0f, &sat), 0.0, 0.0);
        CHECK(!sat); /* saturated_high reports the upper limit only */
    }
    CHECK_NEAR(pi.integ, 0.2, 1e-6); /* frozen while held at the lower limit */
}

static void test_pi_saturated_high_requires_positive_error(void)
{
    tcu_pi_t pi;
    pi.integ = 1.0f; /* integral alone at the limit */
    bool sat = true;
    const float u = tcu_pi_update(&pi, 0.05f, 0.01f, 0.1f, 0.0f, 0.0f, 1.0f, &sat);
    CHECK_NEAR(u, 1.0, 0.0);
    CHECK(!sat);
}

void suite_signal(void)
{
    tt_run("signal.adc_to_volts_endpoints", test_adc_to_volts_endpoints);
    tt_run("signal.celsius_transfer_function", test_celsius_transfer_function);
    tt_run("signal.round_trip_within_half_lsb", test_round_trip_within_half_lsb);
    tt_run("signal.raw_window_temperatures", test_raw_window_temperatures);
    tt_run("signal.ema_step_response", test_ema_step_response);
    tt_run("signal.clamp", test_clamp);
}

void suite_pi(void)
{
    tt_run("pi.proportional_only", test_pi_proportional_only);
    tt_run("pi.integral_accumulates", test_pi_integral_accumulates);
    tt_run("pi.anti_windup_upper", test_pi_anti_windup_upper);
    tt_run("pi.integral_bounded_by_limits", test_pi_integral_bounded_by_limits);
    tt_run("pi.anti_windup_lower", test_pi_anti_windup_lower);
    tt_run("pi.saturated_high_requires_positive_error", test_pi_saturated_high_requires_positive_error);
}
