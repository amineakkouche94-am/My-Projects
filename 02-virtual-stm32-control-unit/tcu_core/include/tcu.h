/*
 * tcu.h -- Thermal Control Unit core, public interface (portable C11, no MCU headers).
 *
 * The core is a pure function of its inputs: one call to tcu_step() per control period
 * (100 ms by default) takes one ADC sample and at most one operator command, and returns
 * the heater duty, the controller state and the fault flags. It never touches hardware,
 * never allocates memory and never blocks, so the same object code runs on the host
 * (unit tests, closed-loop simulation, the P3 SIL harness) and on the Cortex-M4F target.
 *
 * Units used everywhere in the interface:
 *   temperature  degrees Celsius (float)      time      milliseconds (uint32_t, wraps after 49.7 days)
 *   duty         fraction of full heater power, 0.0 .. 1.0 (float)
 *   ADC sample   raw 12-bit count, 0 .. adc_full_scale (uint16_t)
 *
 * Interface version: semantic versioning. A change of TCU_API_VERSION_MAJOR breaks callers;
 * P3 (embedded-sil-validation) vendors this directory at a fixed version and checks it.
 */
#ifndef TCU_H
#define TCU_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define TCU_API_VERSION_MAJOR 1
#define TCU_API_VERSION_MINOR 0
#define TCU_API_VERSION_PATCH 0
#define TCU_API_VERSION       "1.0.0"

/* ---- controller states ------------------------------------------------------------------------ */
typedef enum {
    TCU_STATE_INIT = 0, /* priming the filter: waiting for init_samples valid samples, heater off   */
    TCU_STATE_IDLE,     /* ready, heater off, waiting for START                                    */
    TCU_STATE_RUN,      /* closed-loop PI control, duty limited to 1.0                             */
    TCU_STATE_WARNING,  /* filtered temperature above warn_on_c: control continues, duty limited   */
    TCU_STATE_FAULT     /* latched safe state: heater off until RESET with all conditions cleared   */
} tcu_state_t;

/* ---- fault flags (bit field) ------------------------------------------------------------------ */
#define TCU_FAULT_SENSOR_LOW  (1u << 0) /* raw below raw_min for range_debounce samples (open / short to 0 V) */
#define TCU_FAULT_SENSOR_HIGH (1u << 1) /* raw above raw_max for range_debounce samples (short to Vref)      */
#define TCU_FAULT_STALE       (1u << 2) /* more than stale_limit consecutive periods without a fresh sample  */
#define TCU_FAULT_OVERTEMP    (1u << 3) /* filtered temperature >= trip_c                                    */
#define TCU_FAULT_RATE        (1u << 4) /* jump between consecutive valid samples > rate_limit_c             */
#define TCU_FAULT_NO_RESPONSE (1u << 5) /* duty saturated high for noresp_samples with rise < noresp_min_rise_c */
#define TCU_FAULT_ALL         (0x3Fu)

/* ---- operator commands ------------------------------------------------------------------------ */
typedef enum {
    TCU_CMD_NONE = 0,
    TCU_CMD_START,    /* IDLE -> RUN                                                  */
    TCU_CMD_STOP,     /* RUN/WARNING -> IDLE; accepted (no effect) in other states    */
    TCU_CMD_RESET,    /* FAULT -> IDLE, only if no fault condition is still active    */
    TCU_CMD_SETPOINT, /* value = new setpoint in degC, accepted if within the limits  */
    TCU_CMD_STATUS    /* request an immediate telemetry line (handled by the caller)  */
} tcu_cmd_type_t;

typedef struct {
    tcu_cmd_type_t type;
    float value; /* used by TCU_CMD_SETPOINT only */
} tcu_command_t;

typedef enum {
    TCU_CMD_RESULT_NONE = 0,  /* no command in this step         */
    TCU_CMD_RESULT_OK,        /* accepted                        */
    TCU_CMD_RESULT_REJ_STATE, /* not allowed in the current state */
    TCU_CMD_RESULT_REJ_RANGE, /* setpoint outside the limits     */
    TCU_CMD_RESULT_REJ_ACTIVE /* RESET while a fault is active   */
} tcu_cmd_result_t;

/* ---- events raised by one step (bit field, for the caller's event log) ------------------------ */
#define TCU_EVT_STATE_CHANGED (1u << 0)
#define TCU_EVT_FAULT_LATCHED (1u << 1) /* new bits in faults_latched (see faults_new) */
#define TCU_EVT_COMMAND       (1u << 2) /* a command was processed (see cmd_result)  */

/* ---- configuration ---------------------------------------------------------------------------- */
typedef struct {
    /* sensor and ADC (nominal transfer function, TMP36-like: V = offset + slope * T) */
    float adc_vref_v;           /* ADC reference voltage [V]                         */
    uint16_t adc_full_scale;    /* maximum ADC count (4095 for 12 bits)              */
    float sensor_offset_v;      /* sensor output at 0 degC [V]                       */
    float sensor_slope_v_per_c; /* sensor slope [V/degC]                             */
    uint16_t raw_min;           /* lowest plausible raw count                        */
    uint16_t raw_max;           /* highest plausible raw count                       */
    uint8_t range_debounce;     /* consecutive out-of-window samples before a fault  */
    uint8_t stale_limit;        /* periods without a fresh sample tolerated          */
    uint8_t init_samples;       /* valid samples needed to leave INIT                */
    float filter_alpha;         /* EMA coefficient, 0 < alpha <= 1                   */
    /* control */
    float control_period_s; /* period of tcu_step() [s]                              */
    float kp;               /* proportional gain [1/K]                               */
    float ki;               /* integral gain [1/(K s)]                               */
    float setpoint_default_c;
    float setpoint_min_c;
    float setpoint_max_c;
    /* supervision */
    float warn_on_c;         /* enter WARNING at or above [degC]                      */
    float warn_off_c;        /* leave WARNING below [degC] (hysteresis)               */
    float warn_duty_limit;   /* duty ceiling in WARNING                               */
    float trip_c;            /* over-temperature fault at or above [degC]             */
    float trip_reset_c;      /* over-temperature condition clears below [degC]        */
    float rate_limit_c;      /* largest plausible change between two samples [K]      */
    uint16_t noresp_samples; /* saturated periods before the response check          */
    float noresp_min_rise_c; /* minimum rise expected over that window [K]           */
} tcu_config_t;

/* Error bits returned by tcu_config_validate() */
#define TCU_CFG_ERR_SENSOR (1u << 0)
#define TCU_CFG_ERR_WINDOW (1u << 1)
#define TCU_CFG_ERR_FILTER (1u << 2)
#define TCU_CFG_ERR_GAINS  (1u << 3)
#define TCU_CFG_ERR_LIMITS (1u << 4)
#define TCU_CFG_ERR_COUNTS (1u << 5)

/* ---- step inputs and outputs ------------------------------------------------------------------ */
typedef struct {
    uint16_t adc_raw;  /* last conversion result                         */
    bool sample_fresh; /* true if adc_raw is a new conversion this period */
    tcu_command_t cmd; /* TCU_CMD_NONE when no command                   */
} tcu_inputs_t;

typedef struct {
    float duty; /* heater command 0..1, already limited for the current state */
    tcu_state_t state;
    tcu_state_t prev_state;  /* state before this step                                      */
    uint32_t faults_latched; /* faults remembered until RESET                               */
    uint32_t faults_active;  /* conditions present in this step                             */
    uint32_t faults_new;     /* bits latched for the first time in this step                */
    float temp_raw_c;        /* last valid sample converted to degC                         */
    float temp_filt_c;       /* filtered temperature used by control and supervision        */
    float setpoint_c;
    tcu_cmd_type_t cmd_type; /* command processed in this step                              */
    tcu_cmd_result_t cmd_result;
    uint32_t events; /* TCU_EVT_* raised in this step                               */
} tcu_outputs_t;

/* ---- sub-module state (exposed so the caller can allocate tcu_t statically) ------------------- */
typedef struct {
    float integ; /* integral term, kept within [u_min, u_max] */
} tcu_pi_t;

typedef struct {
    float temp_raw_c;
    float temp_filt_c;
    float temp_prev_c;
    bool have_prev;
    bool primed;
    uint8_t valid_count;
    uint8_t low_count;
    uint8_t high_count;
    uint8_t stale_count;
    bool overtemp; /* over-temperature condition with hysteresis */
    uint16_t noresp_count;
    float noresp_start_c;
} tcu_monitor_t;

typedef struct {
    tcu_config_t cfg;
    tcu_state_t state;
    float setpoint_c;
    float duty;
    bool saturated_high; /* last PI output was at its upper limit with positive error */
    uint32_t faults_latched;
    tcu_pi_t pi;
    tcu_monitor_t mon;
} tcu_t;

/* ---- API --------------------------------------------------------------------------------------- */
const char *tcu_api_version(void);
void tcu_config_default(tcu_config_t *cfg);
uint32_t tcu_config_validate(const tcu_config_t *cfg); /* 0 = valid, else TCU_CFG_ERR_* bits */
void tcu_init(tcu_t *t, const tcu_config_t *cfg);      /* cfg must be valid                  */
void tcu_step(tcu_t *t, const tcu_inputs_t *in, tcu_outputs_t *out);
const char *tcu_state_name(tcu_state_t s);

/* signal conditioning (tcu_signal.c) */
float tcu_adc_to_volts(const tcu_config_t *cfg, uint16_t raw);
float tcu_volts_to_celsius(const tcu_config_t *cfg, float volts);
float tcu_adc_to_celsius(const tcu_config_t *cfg, uint16_t raw);
float tcu_ema(float previous, float sample, float alpha);
float tcu_clampf(float v, float lo, float hi);

/* PI controller with conditional-integration anti-windup (tcu_pi.c) */
void tcu_pi_reset(tcu_pi_t *pi);
float tcu_pi_update(tcu_pi_t *pi, float kp, float ki, float ts, float error, float u_min, float u_max,
                    bool *saturated_high);

#ifdef __cplusplus
}
#endif
#endif /* TCU_H */
