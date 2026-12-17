/* hal_host.h -- extra functions of the host HAL (not part of hal.h). */
#ifndef HAL_HOST_H
#define HAL_HOST_H

#include <stdio.h>

#include "vworld.h"

void hal_host_attach(vworld_t *world, FILE *out); /* out may be NULL to discard frames */
uint32_t hal_host_pwm_counts(void);

#endif /* HAL_HOST_H */
