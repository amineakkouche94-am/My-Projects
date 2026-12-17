/* tcu_pi.c -- discrete PI controller, positional form, with conditional-integration anti-windup.
 *
 *   u_raw = kp * e + (I + ki * Ts * e)
 *   u     = clamp(u_raw, u_min, u_max)
 *   The integral update is discarded when u_raw is beyond a limit and the error would push it
 *   further (e > 0 at the upper limit, e < 0 at the lower limit). The stored integral is then kept
 *   inside [u_min, u_max] so that it can never hold more than one full actuator range.
 */
#include "tcu.h"

void tcu_pi_reset(tcu_pi_t *pi)
{
    pi->integ = 0.0f;
}

float tcu_pi_update(tcu_pi_t *pi, float kp, float ki, float ts, float error, float u_min, float u_max,
                    bool *saturated_high)
{
    float integ_next = pi->integ + ki * ts * error;
    const float u_raw = kp * error + integ_next;
    float u = u_raw;
    bool sat_high = false;

    if (u_raw >= u_max) {
        u = u_max;
        sat_high = error > 0.0f;
        if (error > 0.0f) {
            integ_next = pi->integ; /* freeze: integrating would only wind up */
        }
    } else if (u_raw <= u_min) {
        u = u_min;
        if (error < 0.0f) {
            integ_next = pi->integ;
        }
    }
    pi->integ = tcu_clampf(integ_next, u_min, u_max);
    if (saturated_high != NULL) {
        *saturated_high = sat_high;
    }
    return u;
}
