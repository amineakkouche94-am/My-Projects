/* vworld.c -- thermal plant, sensor/ADC model, fault injection and operator script. */
#include "vworld.h"

/* Plant parameters (round numbers for a small heated block):
 *   C = 40 J/K, R_th = 2.5 K/W  -> tau = R_th * C = 100 s
 *   P_max = 30 W                -> steady-state rise at full power = P_max * R_th = 75 K
 *   T_amb = 25 degC             -> highest reachable temperature 100 degC (above the 85 degC trip)
 * Sensor: nominal TMP36-style transfer function, no offset, gain error, noise or lag. */
void vworld_default_params(vw_params_t *p)
{
    p->heat_capacity_j_per_k = 40.0f;
    p->thermal_resistance_k_per_w = 2.5f;
    p->heater_power_w = 30.0f;
    p->ambient_c = 25.0f;
    p->initial_c = 25.0f;
    p->sensor_offset_v = 0.5f;
    p->sensor_slope_v_per_c = 0.010f;
    p->adc_vref_v = 3.3f;
    p->adc_full_scale = 4095u;
}

uint16_t vworld_celsius_to_raw(const vw_params_t *p, float temp_c)
{
    const float volts = p->sensor_offset_v + p->sensor_slope_v_per_c * temp_c;
    const float counts = volts / p->adc_vref_v * (float)p->adc_full_scale;
    if (!(counts > 0.0f)) {
        return 0u;
    }
    if (counts >= (float)p->adc_full_scale) {
        return p->adc_full_scale;
    }
    return (uint16_t)(counts + 0.5f);
}

void vworld_init(vworld_t *w, const vw_params_t *p, const vw_scenario_t *sc)
{
    w->p = *p;
    w->sc = sc;
    w->next_event = 0u;
    w->t_ms = 0u;
    w->temp_c = p->initial_c;
    w->ambient_c = p->ambient_c;
    w->duty_applied = 0.0f;
    w->power_w = 0.0f;
    w->temp_max_c = p->initial_c;
    w->sensor = VW_SENSOR_NORMAL;
    w->heater = VW_HEATER_NORMAL;
    w->stuck_raw = 0u;
    w->s_head = 0u;
    w->s_count = 0u;
    w->script_overflow = 0u;
}

static void script_push(vworld_t *w, char c)
{
    if (w->s_count >= VW_SCRIPT_MAX) {
        w->script_overflow++;
        return;
    }
    w->script[(w->s_head + w->s_count) % VW_SCRIPT_MAX] = c;
    w->s_count++;
}

static void apply_event(vworld_t *w, const vw_event_t *e)
{
    switch (e->type) {
    case VW_EV_CMD:
        for (const char *s = e->text; *s != '\0'; s++) {
            script_push(w, *s);
        }
        script_push(w, '\n');
        break;
    case VW_EV_AMBIENT:
        w->ambient_c = e->value;
        break;
    case VW_EV_SENSOR:
        if ((vw_sensor_mode_t)e->mode == VW_SENSOR_STUCK) {
            w->stuck_raw = vworld_celsius_to_raw(&w->p, w->temp_c);
        }
        w->sensor = (vw_sensor_mode_t)e->mode;
        break;
    case VW_EV_HEATER:
        w->heater = (vw_heater_mode_t)e->mode;
        break;
    default:
        break;
    }
}

void vworld_advance(vworld_t *w, uint32_t dt_ms, float duty)
{
    w->duty_applied = duty;
    float power_w = 0.0f;
    if (w->heater == VW_HEATER_NORMAL) {
        power_w = duty * w->p.heater_power_w;
    } else if (w->heater == VW_HEATER_STUCK_ON) {
        power_w = w->p.heater_power_w;
    }
    w->power_w = power_w;
    const float dt_s = (float)dt_ms / 1000.0f;
    const float loss_w = (w->temp_c - w->ambient_c) / w->p.thermal_resistance_k_per_w;
    w->temp_c += dt_s / w->p.heat_capacity_j_per_k * (power_w - loss_w);
    if (w->temp_c > w->temp_max_c) {
        w->temp_max_c = w->temp_c;
    }
    w->t_ms += dt_ms;
    while (w->sc != 0 && w->next_event < w->sc->n_events && w->sc->events[w->next_event].t_ms <= w->t_ms) {
        apply_event(w, &w->sc->events[w->next_event]);
        w->next_event++;
    }
}

bool vworld_sample(vworld_t *w, uint16_t *raw)
{
    switch (w->sensor) {
    case VW_SENSOR_OPEN:
        *raw = 0u;
        return true;
    case VW_SENSOR_SHORT_VREF:
        *raw = w->p.adc_full_scale;
        return true;
    case VW_SENSOR_STUCK:
        *raw = w->stuck_raw;
        return true;
    case VW_SENSOR_STALE:
        return false;
    case VW_SENSOR_NORMAL:
    default:
        *raw = vworld_celsius_to_raw(&w->p, w->temp_c);
        return true;
    }
}

int vworld_getc(vworld_t *w)
{
    if (w->s_count == 0u) {
        return -1;
    }
    const char c = w->script[w->s_head];
    w->s_head = (uint16_t)((w->s_head + 1u) % VW_SCRIPT_MAX);
    w->s_count--;
    return (unsigned char)c;
}

bool vworld_done(const vworld_t *w)
{
    return w->sc != 0 && w->sc->duration_ms != 0u && w->t_ms >= w->sc->duration_ms;
}

const vw_scenario_t *vworld_find_scenario(const char *name)
{
    for (uint32_t i = 0u; i < vw_scenario_count; i++) {
        const char *a = vw_scenarios[i].name;
        const char *b = name;
        while (*a != '\0' && *a == *b) {
            a++;
            b++;
        }
        if (*a == '\0' && *b == '\0') {
            return &vw_scenarios[i];
        }
    }
    return 0;
}
