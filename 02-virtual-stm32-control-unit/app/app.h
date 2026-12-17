/*
 * app.h -- time-triggered application: 10 ms tick, 100 ms control task, 1 s telemetry task.
 * Depends only on tcu_core and hal.h, so it is identical on the host, in QEMU and on the board.
 */
#ifndef APP_H
#define APP_H

#include "tcu.h"
#include "tcu_protocol.h"

#define APP_CONTROL_DIV   10u  /* control task every 10 ticks  = 100 ms */
#define APP_TELEMETRY_DIV 100u /* telemetry every 100 ticks    = 1 s    */
#define APP_CMD_QUEUE     4u   /* commands waiting for the next control step */

typedef struct {
    uint32_t ticks;    /* ticks processed                       */
    uint32_t overruns; /* ticks missed (elapsed > 1)            */
    uint32_t control_steps;
    uint32_t frames_tx;      /* frames written to the UART            */
    uint32_t frames_dropped; /* frames that did not fit the buffer    */
    uint32_t cmd_rx;         /* well-formed commands received         */
    uint32_t cmd_bad;        /* malformed, unknown or over-long lines */
    uint32_t cmd_busy;       /* commands rejected because the queue was full */
} app_stats_t;

typedef struct {
    tcu_t tcu;
    tcu_outputs_t last;
    tcu_linebuf_t rx;
    tcu_command_t queue[APP_CMD_QUEUE];
    uint8_t q_head;
    uint8_t q_count;
    uint32_t t_ms;
    uint32_t tick;
    app_stats_t stats;
} app_t;

void app_init(app_t *app, const tcu_config_t *cfg);
/* Emit the boot event: "$EVT,0,BOOT,<api version>,<tag>". */
void app_boot(app_t *app, const char *tag);
/* One scheduler pass for `elapsed` ticks (from hal_wait_tick()). */
void app_tick(app_t *app, uint32_t elapsed);
/* Loop until hal_should_stop(). */
void app_run(app_t *app);

#endif /* APP_H */
