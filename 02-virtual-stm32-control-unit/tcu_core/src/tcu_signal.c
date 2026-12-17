/* tcu_signal.c -- ADC count -> volts -> degC conversion, exponential moving average, clamping. */
#include "tcu.h"

float tcu_clampf(float v, float lo, float hi)
{
    if (v < lo) {
        return lo;
    }
    if (v > hi) {
        return hi;
    }
    return v;
}

/* raw * Vref / full_scale. A 12-bit count with Vref = 3.3 V gives 0.806 mV per LSB. */
float tcu_adc_to_volts(const tcu_config_t *cfg, uint16_t raw)
{
    return (float)raw * cfg->adc_vref_v / (float)cfg->adc_full_scale;
}

/* Inverse of the nominal sensor transfer function V = offset + slope * T. */
float tcu_volts_to_celsius(const tcu_config_t *cfg, float volts)
{
    return (volts - cfg->sensor_offset_v) / cfg->sensor_slope_v_per_c;
}

float tcu_adc_to_celsius(const tcu_config_t *cfg, uint16_t raw)
{
    return tcu_volts_to_celsius(cfg, tcu_adc_to_volts(cfg, raw));
}

/* First-order IIR low-pass y[k] = y[k-1] + alpha * (x[k] - y[k-1]).
 * Equivalent time constant at sampling period Ts: tau = -Ts / ln(1 - alpha) (0.28 s for 0.3 at 10 Hz). */
float tcu_ema(float previous, float sample, float alpha)
{
    return previous + alpha * (sample - previous);
}
