/*
 * vworld.h -- virtual world used by the host and QEMU back ends in place of real hardware:
 *   - lumped thermal plant  C dT/dt = P_heater - (T - T_amb) / R_th   (forward Euler, 10 ms step)
 *   - ideal sensor + ADC    V = 0.5 V + 10 mV/degC * T, raw = round(V / Vref * 4095), clamped
 *   - fault injection       sensor open / short / stuck / stale, heater stuck-on / open
 *   - operator script       command lines delivered as UART bytes at scripted times
 * The plant and sensor are models with stated parameters, not measurements of a real heater.
 */
#ifndef VWORLD_H
#define VWORLD_H

#include <stdbool.h>
#include <stdint.h>

typedef enum {
    VW_SENSOR_NORMAL = 0,
    VW_SENSOR_OPEN,       /* signal line open, pulled to 0 V   -> raw 0          */
    VW_SENSOR_SHORT_VREF, /* signal shorted to the reference   -> raw full scale */
    VW_SENSOR_STUCK,      /* output frozen at its last value                     */
    VW_SENSOR_STALE       /* conversions stop completing (no fresh sample)       */
} vw_sensor_mode_t;

typedef enum {
    VW_HEATER_NORMAL = 0,
    VW_HEATER_STUCK_ON, /* switch shorted: full power whatever the command */
    VW_HEATER_OPEN      /* element open: no power                         */
} vw_heater_mode_t;

typedef enum { VW_EV_CMD = 0, VW_EV_AMBIENT, VW_EV_SENSOR, VW_EV_HEATER } vw_event_type_t;

typedef struct {
    uint32_t t_ms;
    vw_event_type_t type;
    const char *text; /* VW_EV_CMD: command line without terminator          */
    float value;      /* VW_EV_AMBIENT: new ambient temperature [degC]        */
    int mode;         /* VW_EV_SENSOR / VW_EV_HEATER: vw_*_mode_t value       */
} vw_event_t;

typedef struct {
    const char *name;
    const char *summary;
    const vw_event_t *events;
    uint32_t n_events;
    uint32_t duration_ms; /* 0 = run until stopped externally (interactive) */
} vw_scenario_t;

typedef struct {
    float heat_capacity_j_per_k;      /* C      */
    float thermal_resistance_k_per_w; /* R_th   */
    float heater_power_w;             /* P_max  */
    float ambient_c;                  /* initial T_amb */
    float initial_c;                  /* initial plant temperature */
    float sensor_offset_v;
    float sensor_slope_v_per_c;
    float adc_vref_v;
    uint16_t adc_full_scale;
} vw_params_t;

#define VW_SCRIPT_MAX 160u

typedef struct {
    vw_params_t p;
    const vw_scenario_t *sc;
    uint32_t next_event;
    uint32_t t_ms;
    float temp_c;
    float ambient_c;
    float duty_applied; /* duty read from the PWM register  */
    float power_w;      /* heater power actually delivered */
    float temp_max_c;
    vw_sensor_mode_t sensor;
    vw_heater_mode_t heater;
    uint16_t stuck_raw;
    char script[VW_SCRIPT_MAX];
    uint16_t s_head;
    uint16_t s_count;
    uint32_t script_overflow;
} vworld_t;

void vworld_default_params(vw_params_t *p);
void vworld_init(vworld_t *w, const vw_params_t *p, const vw_scenario_t *sc);
/* Integrate the plant over dt_ms with the duty applied during that interval, then apply the
 * scenario events whose time has been reached. */
void vworld_advance(vworld_t *w, uint32_t dt_ms, float duty);
bool vworld_sample(vworld_t *w, uint16_t *raw); /* false = no fresh conversion */
int vworld_getc(vworld_t *w);                   /* scripted operator byte or -1 */
bool vworld_done(const vworld_t *w);
uint16_t vworld_celsius_to_raw(const vw_params_t *p, float temp_c);

extern const vw_scenario_t vw_scenarios[];
extern const uint32_t vw_scenario_count;
const vw_scenario_t *vworld_find_scenario(const char *name); /* NULL if unknown */

#endif /* VWORLD_H */
