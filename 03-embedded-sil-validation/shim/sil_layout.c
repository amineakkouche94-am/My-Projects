/* Layout export for the Python ctypes mirror of tcu.h.
 * The harness compares every size and field offset below with its own ctypes structures at load
 * time (tests/test_ffi.py), so a mismatch between tcu.h and sil/tcu_ffi.py fails loudly instead of
 * corrupting memory. This file is part of the SIL harness, not of the vendored core. */
#include <stddef.h>
#include <string.h>

#include "tcu.h"

size_t sil_layout_count(void);
const char *sil_layout_name(size_t i);
size_t sil_layout_value(size_t i);
size_t sil_layout_find(const char *name);

#define SZ(T)      {#T, sizeof(T)}
#define OF(T, F)   {#T "." #F, offsetof(T, F)}

typedef struct {
    const char *name;
    size_t value;
} sil_entry_t;

static const sil_entry_t k_layout[] = {
    SZ(tcu_command_t), OF(tcu_command_t, type), OF(tcu_command_t, value),
    SZ(tcu_config_t), OF(tcu_config_t, adc_vref_v), OF(tcu_config_t, adc_full_scale), OF(tcu_config_t, sensor_offset_v),
    OF(tcu_config_t, sensor_slope_v_per_c), OF(tcu_config_t, raw_min), OF(tcu_config_t, raw_max),
    OF(tcu_config_t, range_debounce), OF(tcu_config_t, stale_limit), OF(tcu_config_t, init_samples),
    OF(tcu_config_t, filter_alpha), OF(tcu_config_t, control_period_s), OF(tcu_config_t, kp), OF(tcu_config_t, ki),
    OF(tcu_config_t, setpoint_default_c), OF(tcu_config_t, setpoint_min_c), OF(tcu_config_t, setpoint_max_c),
    OF(tcu_config_t, warn_on_c), OF(tcu_config_t, warn_off_c), OF(tcu_config_t, warn_duty_limit), OF(tcu_config_t, trip_c),
    OF(tcu_config_t, trip_reset_c), OF(tcu_config_t, rate_limit_c), OF(tcu_config_t, noresp_samples),
    OF(tcu_config_t, noresp_min_rise_c),
    SZ(tcu_inputs_t), OF(tcu_inputs_t, adc_raw), OF(tcu_inputs_t, sample_fresh), OF(tcu_inputs_t, cmd),
    SZ(tcu_outputs_t), OF(tcu_outputs_t, duty), OF(tcu_outputs_t, state), OF(tcu_outputs_t, prev_state),
    OF(tcu_outputs_t, faults_latched), OF(tcu_outputs_t, faults_active), OF(tcu_outputs_t, faults_new),
    OF(tcu_outputs_t, temp_raw_c), OF(tcu_outputs_t, temp_filt_c), OF(tcu_outputs_t, setpoint_c),
    OF(tcu_outputs_t, cmd_type), OF(tcu_outputs_t, cmd_result), OF(tcu_outputs_t, events),
    SZ(tcu_pi_t), OF(tcu_pi_t, integ),
    SZ(tcu_monitor_t), OF(tcu_monitor_t, temp_raw_c), OF(tcu_monitor_t, temp_filt_c), OF(tcu_monitor_t, temp_prev_c),
    OF(tcu_monitor_t, have_prev), OF(tcu_monitor_t, primed), OF(tcu_monitor_t, valid_count), OF(tcu_monitor_t, low_count),
    OF(tcu_monitor_t, high_count), OF(tcu_monitor_t, stale_count), OF(tcu_monitor_t, overtemp),
    OF(tcu_monitor_t, noresp_count), OF(tcu_monitor_t, noresp_start_c),
    SZ(tcu_t), OF(tcu_t, cfg), OF(tcu_t, state), OF(tcu_t, setpoint_c), OF(tcu_t, duty), OF(tcu_t, saturated_high),
    OF(tcu_t, faults_latched), OF(tcu_t, pi), OF(tcu_t, mon),
    SZ(tcu_state_t), SZ(tcu_cmd_type_t), SZ(tcu_cmd_result_t), SZ(bool),
};

size_t sil_layout_count(void)
{
    return sizeof k_layout / sizeof k_layout[0];
}

const char *sil_layout_name(size_t i)
{
    return (i < sil_layout_count()) ? k_layout[i].name : NULL;
}

size_t sil_layout_value(size_t i)
{
    return (i < sil_layout_count()) ? k_layout[i].value : 0u;
}

size_t sil_layout_find(const char *name)
{
    for (size_t i = 0u; i < sil_layout_count(); ++i) {
        if (strcmp(k_layout[i].name, name) == 0) {
            return i;
        }
    }
    return (size_t)-1;
}
