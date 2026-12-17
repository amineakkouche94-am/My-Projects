/* tcu.c -- configuration, signal supervision, state machine and control law of the TCU core.
 *
 * One call of tcu_step() performs, in this order:
 *   1. sample processing  : freshness, range window, conversion, rate plausibility, EMA filter
 *   2. fault evaluation   : active conditions -> latched faults
 *   3. command handling   : START / STOP / RESET / SP / STATUS
 *   4. state machine      : any latched fault forces FAULT; INIT -> IDLE; RUN <-> WARNING
 *   5. control            : PI in RUN and WARNING, duty 0 in every other state
 * The no-response check uses the saturation flag of the previous step (one period of delay).
 */
#include <math.h>

#include "tcu.h"

const char *tcu_api_version(void)
{
    return TCU_API_VERSION;
}

void tcu_config_default(tcu_config_t *cfg)
{
    cfg->adc_vref_v = 3.3f;
    cfg->adc_full_scale = 4095u;
    cfg->sensor_offset_v = 0.5f;
    cfg->sensor_slope_v_per_c = 0.010f;
    cfg->raw_min = 100u;  /* 0.081 V -> -41.9 degC  */
    cfg->raw_max = 2300u; /* 1.853 V -> 135.3 degC  */
    cfg->range_debounce = 3u;
    cfg->stale_limit = 5u;
    cfg->init_samples = 5u;
    cfg->filter_alpha = 0.3f;
    cfg->control_period_s = 0.1f;
    /* SIMC rule (Skogestad, 2003) for the first-order model K = 75 K per unit duty, tau = 100 s,
     * negligible delay, desired closed-loop time constant lambda = 20 s:
     * kp = tau / (K * lambda) = 1/15 per K, Ti = min(tau, 4 * lambda) = 80 s, ki = kp / Ti = 1/1200. */
    cfg->kp = 1.0f / 15.0f;
    cfg->ki = 1.0f / 1200.0f;
    cfg->setpoint_default_c = 45.0f;
    cfg->setpoint_min_c = 20.0f;
    cfg->setpoint_max_c = 65.0f;
    cfg->warn_on_c = 70.0f;
    cfg->warn_off_c = 68.0f;
    cfg->warn_duty_limit = 0.3f;
    cfg->trip_c = 85.0f;
    cfg->trip_reset_c = 80.0f;
    cfg->rate_limit_c = 5.0f;
    cfg->noresp_samples = 600u; /* 60 s at 10 Hz */
    cfg->noresp_min_rise_c = 2.0f;
}

static bool finite_positive(float v)
{
    return isfinite(v) && v > 0.0f;
}

uint32_t tcu_config_validate(const tcu_config_t *cfg)
{
    uint32_t err = 0u;
    if (!finite_positive(cfg->adc_vref_v) || cfg->adc_full_scale == 0u || !isfinite(cfg->sensor_offset_v) ||
        !finite_positive(cfg->sensor_slope_v_per_c)) {
        err |= TCU_CFG_ERR_SENSOR;
    }
    if (cfg->raw_min >= cfg->raw_max || cfg->raw_max > cfg->adc_full_scale) {
        err |= TCU_CFG_ERR_WINDOW;
    }
    if (!(cfg->filter_alpha > 0.0f && cfg->filter_alpha <= 1.0f)) {
        err |= TCU_CFG_ERR_FILTER;
    }
    if (!finite_positive(cfg->control_period_s) || !(cfg->kp >= 0.0f) || !(cfg->ki >= 0.0f) || !isfinite(cfg->kp) ||
        !isfinite(cfg->ki)) {
        err |= TCU_CFG_ERR_GAINS;
    }
    if (!(cfg->setpoint_min_c <= cfg->setpoint_default_c && cfg->setpoint_default_c <= cfg->setpoint_max_c) ||
        !(cfg->setpoint_max_c < cfg->warn_off_c) || !(cfg->warn_off_c < cfg->warn_on_c) ||
        !(cfg->warn_on_c < cfg->trip_c) || !(cfg->trip_reset_c < cfg->trip_c) ||
        !(cfg->warn_duty_limit >= 0.0f && cfg->warn_duty_limit <= 1.0f) || !finite_positive(cfg->rate_limit_c) ||
        !(cfg->noresp_min_rise_c >= 0.0f)) {
        err |= TCU_CFG_ERR_LIMITS;
    }
    if (cfg->range_debounce == 0u || cfg->init_samples == 0u || cfg->noresp_samples == 0u) {
        err |= TCU_CFG_ERR_COUNTS;
    }
    return err;
}

const char *tcu_state_name(tcu_state_t s)
{
    switch (s) {
    case TCU_STATE_INIT:
        return "INIT";
    case TCU_STATE_IDLE:
        return "IDLE";
    case TCU_STATE_RUN:
        return "RUN";
    case TCU_STATE_WARNING:
        return "WARN";
    case TCU_STATE_FAULT:
        return "FAULT";
    default:
        return "?";
    }
}

static void monitor_reset(tcu_monitor_t *m)
{
    m->temp_raw_c = 0.0f;
    m->temp_filt_c = 0.0f;
    m->temp_prev_c = 0.0f;
    m->have_prev = false;
    m->primed = false;
    m->valid_count = 0u;
    m->low_count = 0u;
    m->high_count = 0u;
    m->stale_count = 0u;
    m->overtemp = false;
    m->noresp_count = 0u;
    m->noresp_start_c = 0.0f;
}

void tcu_init(tcu_t *t, const tcu_config_t *cfg)
{
    t->cfg = *cfg;
    t->state = TCU_STATE_INIT;
    t->setpoint_c = cfg->setpoint_default_c;
    t->duty = 0.0f;
    t->saturated_high = false;
    t->faults_latched = 0u;
    tcu_pi_reset(&t->pi);
    monitor_reset(&t->mon);
}

/* fabsf() is not used: freestanding builds have no C library and no builtin expansion. */
static float absf(float v)
{
    return (v < 0.0f) ? -v : v;
}

static uint8_t inc_sat8(uint8_t v)
{
    return (v < UINT8_MAX) ? (uint8_t)(v + 1u) : v;
}

/* Step 1 + 2: process the sample and return the fault conditions active in this step. */
static uint32_t supervise(tcu_t *t, const tcu_inputs_t *in)
{
    const tcu_config_t *c = &t->cfg;
    tcu_monitor_t *m = &t->mon;
    uint32_t active = 0u;

    if (in->sample_fresh) {
        m->stale_count = 0u;
        const uint16_t raw = in->adc_raw;
        m->low_count = (raw < c->raw_min) ? inc_sat8(m->low_count) : 0u;
        m->high_count = (raw > c->raw_max) ? inc_sat8(m->high_count) : 0u;
        if (raw >= c->raw_min && raw <= c->raw_max) {
            const float temp = tcu_adc_to_celsius(c, raw);
            if (m->have_prev && absf(temp - m->temp_prev_c) > c->rate_limit_c) {
                active |= TCU_FAULT_RATE;
            }
            m->temp_prev_c = temp;
            m->have_prev = true;
            m->temp_raw_c = temp;
            m->temp_filt_c = m->primed ? tcu_ema(m->temp_filt_c, temp, c->filter_alpha) : temp;
            m->primed = true;
            m->valid_count = inc_sat8(m->valid_count);
        } else {
            m->valid_count = 0u;  /* hold the last valid temperature */
            m->have_prev = false; /* the rate check compares consecutive valid samples only */
        }
    } else {
        m->stale_count = inc_sat8(m->stale_count);
        m->have_prev = false;
    }

    if (m->low_count >= c->range_debounce) {
        active |= TCU_FAULT_SENSOR_LOW;
    }
    if (m->high_count >= c->range_debounce) {
        active |= TCU_FAULT_SENSOR_HIGH;
    }
    if (m->stale_count > c->stale_limit) {
        active |= TCU_FAULT_STALE;
    }
    if (m->primed) {
        if (m->temp_filt_c >= c->trip_c) {
            m->overtemp = true;
        } else if (m->temp_filt_c < c->trip_reset_c) {
            m->overtemp = false;
        }
    }
    if (m->overtemp) {
        active |= TCU_FAULT_OVERTEMP;
    }

    /* no-response check: heating demanded at full output, yet the measured temperature does not rise */
    if (t->saturated_high && m->primed) {
        if (m->noresp_count == 0u) {
            m->noresp_start_c = m->temp_filt_c;
        }
        m->noresp_count++;
        if (m->noresp_count >= c->noresp_samples) {
            if (m->temp_filt_c - m->noresp_start_c < c->noresp_min_rise_c) {
                active |= TCU_FAULT_NO_RESPONSE;
            }
            m->noresp_count = 0u; /* next window starts at the next saturated step */
        }
    } else {
        m->noresp_count = 0u;
    }
    return active;
}

static tcu_cmd_result_t handle_command(tcu_t *t, const tcu_command_t *cmd, uint32_t active)
{
    switch (cmd->type) {
    case TCU_CMD_START:
        if (t->state != TCU_STATE_IDLE) {
            return TCU_CMD_RESULT_REJ_STATE;
        }
        tcu_pi_reset(&t->pi);
        t->state = TCU_STATE_RUN;
        return TCU_CMD_RESULT_OK;
    case TCU_CMD_STOP:
        if (t->state == TCU_STATE_RUN || t->state == TCU_STATE_WARNING) {
            t->state = TCU_STATE_IDLE;
        }
        return TCU_CMD_RESULT_OK;
    case TCU_CMD_RESET:
        if (t->state != TCU_STATE_FAULT) {
            return TCU_CMD_RESULT_REJ_STATE;
        }
        /* Refused while any condition is present in this step, including the event-type faults
         * (RATE, NO_RESPONSE) detected in this very step: otherwise a fault found in the same period
         * as the RESET would be latched and erased at once (defect found by fsm.random_invariants). */
        if (active != 0u) {
            return TCU_CMD_RESULT_REJ_ACTIVE;
        }
        t->faults_latched = 0u;
        t->mon.noresp_count = 0u;
        t->mon.have_prev = false; /* do not compare across the fault period */
        t->state = TCU_STATE_IDLE;
        return TCU_CMD_RESULT_OK;
    case TCU_CMD_SETPOINT:
        if (!isfinite(cmd->value) || cmd->value < t->cfg.setpoint_min_c || cmd->value > t->cfg.setpoint_max_c) {
            return TCU_CMD_RESULT_REJ_RANGE;
        }
        t->setpoint_c = cmd->value;
        return TCU_CMD_RESULT_OK;
    case TCU_CMD_STATUS:
        return TCU_CMD_RESULT_OK;
    case TCU_CMD_NONE:
    default:
        return TCU_CMD_RESULT_NONE;
    }
}

void tcu_step(tcu_t *t, const tcu_inputs_t *in, tcu_outputs_t *out)
{
    const tcu_config_t *c = &t->cfg;
    const tcu_state_t prev = t->state;

    const uint32_t active = supervise(t, in);
    const uint32_t newly = active & ~t->faults_latched;
    t->faults_latched |= active;

    const tcu_cmd_result_t result = handle_command(t, &in->cmd, active);

    if (t->faults_latched != 0u) {
        t->state = TCU_STATE_FAULT;
    } else if (t->state == TCU_STATE_INIT && t->mon.valid_count >= c->init_samples) {
        t->state = TCU_STATE_IDLE;
    } else if (t->state == TCU_STATE_RUN && t->mon.temp_filt_c >= c->warn_on_c) {
        t->state = TCU_STATE_WARNING;
    } else if (t->state == TCU_STATE_WARNING && t->mon.temp_filt_c < c->warn_off_c) {
        t->state = TCU_STATE_RUN;
    }

    if (t->state == TCU_STATE_RUN || t->state == TCU_STATE_WARNING) {
        const float u_max = (t->state == TCU_STATE_WARNING) ? c->warn_duty_limit : 1.0f;
        t->duty = tcu_pi_update(&t->pi, c->kp, c->ki, c->control_period_s, t->setpoint_c - t->mon.temp_filt_c, 0.0f,
                                u_max, &t->saturated_high);
    } else {
        t->duty = 0.0f;
        t->saturated_high = false;
        tcu_pi_reset(&t->pi);
    }

    out->duty = t->duty;
    out->state = t->state;
    out->prev_state = prev;
    out->faults_latched = t->faults_latched;
    out->faults_active = active;
    out->faults_new = newly;
    out->temp_raw_c = t->mon.temp_raw_c;
    out->temp_filt_c = t->mon.temp_filt_c;
    out->setpoint_c = t->setpoint_c;
    out->cmd_type = in->cmd.type;
    out->cmd_result = result;
    out->events = 0u;
    if (t->state != prev) {
        out->events |= TCU_EVT_STATE_CHANGED;
    }
    if (newly != 0u) {
        out->events |= TCU_EVT_FAULT_LATCHED;
    }
    if (result != TCU_CMD_RESULT_NONE) {
        out->events |= TCU_EVT_COMMAND;
    }
}
