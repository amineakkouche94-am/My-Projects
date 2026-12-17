/* app.c -- cooperative time-triggered scheduler around the TCU core.
 *
 * Every tick (10 ms):   drain the UART receiver (at most APP_RX_BUDGET bytes) into the line buffer,
 *                       parse complete lines, queue valid commands.
 * Every 10th tick:      control task: sample -> tcu_step() -> PWM -> status indicator -> event frames.
 * Every 100th tick:     telemetry frame (after the control task of the same tick).
 * A command waits at most one control period (100 ms) before it is executed; one command is
 * executed per control step, the queue holds APP_CMD_QUEUE commands.
 */
#include "app.h"

#include "hal.h"

#define APP_RX_BUDGET 128u

static void emit(app_t *app, const char *frame, size_t n)
{
    if (n == 0u) {
        app->stats.frames_dropped++;
        return;
    }
    hal_uart_write(frame, n);
    app->stats.frames_tx++;
}

static void emit_event(app_t *app, const char *kind, const char *arg1, const char *arg2)
{
    char frame[TCU_FRAME_MAX];
    emit(app, frame, tcu_format_event(frame, sizeof frame, app->t_ms, kind, arg1, arg2));
}

static void emit_telemetry(app_t *app)
{
    char frame[TCU_FRAME_MAX];
    emit(app, frame, tcu_format_telemetry(frame, sizeof frame, app->t_ms, &app->last));
}

static void hex2(char out[3], uint32_t v)
{
    static const char hex[] = "0123456789ABCDEF";
    out[0] = hex[(v >> 4) & 0x0Fu];
    out[1] = hex[v & 0x0Fu];
    out[2] = '\0';
}

void app_init(app_t *app, const tcu_config_t *cfg)
{
    tcu_init(&app->tcu, cfg);
    app->last.duty = 0.0f;
    app->last.state = TCU_STATE_INIT;
    app->last.prev_state = TCU_STATE_INIT;
    app->last.faults_latched = 0u;
    app->last.faults_active = 0u;
    app->last.faults_new = 0u;
    app->last.temp_raw_c = 0.0f;
    app->last.temp_filt_c = 0.0f;
    app->last.setpoint_c = cfg->setpoint_default_c;
    app->last.cmd_type = TCU_CMD_NONE;
    app->last.cmd_result = TCU_CMD_RESULT_NONE;
    app->last.events = 0u;
    tcu_linebuf_init(&app->rx);
    app->q_head = 0u;
    app->q_count = 0u;
    app->t_ms = 0u;
    app->tick = 0u;
    app->stats = (app_stats_t){0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u};
    hal_pwm_set(0.0f);
    hal_status_indicator(TCU_STATE_INIT);
}

void app_boot(app_t *app, const char *tag)
{
    emit_event(app, "BOOT", tcu_api_version(), tag);
}

static void enqueue(app_t *app, const tcu_command_t *cmd)
{
    if (app->q_count >= APP_CMD_QUEUE) {
        app->stats.cmd_busy++;
        emit_event(app, "CMD", tcu_command_name(cmd->type), "BUSY");
        return;
    }
    app->queue[(app->q_head + app->q_count) % APP_CMD_QUEUE] = *cmd;
    app->q_count++;
    app->stats.cmd_rx++;
}

static void rx_task(app_t *app)
{
    for (uint32_t budget = APP_RX_BUDGET; budget > 0u; budget--) {
        const int c = hal_uart_getc();
        if (c < 0) {
            return;
        }
        const char *line = NULL;
        size_t len = 0u;
        const tcu_line_status_t ls = tcu_linebuf_push(&app->rx, (char)c, &line, &len);
        if (ls == TCU_LINE_OVERFLOW) {
            app->stats.cmd_bad++;
            emit_event(app, "CMD", "LINE", "LENGTH");
        } else if (ls == TCU_LINE_READY) {
            tcu_command_t cmd;
            const tcu_parse_status_t ps = tcu_parse_command(line, len, &cmd);
            if (ps == TCU_PARSE_OK) {
                enqueue(app, &cmd);
            } else if (ps != TCU_PARSE_EMPTY) {
                app->stats.cmd_bad++;
                emit_event(app, "CMD", "LINE", ps == TCU_PARSE_UNKNOWN ? "UNKNOWN" : "SYNTAX");
            }
        }
    }
}

static void control_task(app_t *app)
{
    tcu_inputs_t in;
    in.adc_raw = 0u;
    in.sample_fresh = hal_adc_sample(&in.adc_raw);
    in.cmd.type = TCU_CMD_NONE;
    in.cmd.value = 0.0f;
    if (app->q_count > 0u) {
        in.cmd = app->queue[app->q_head];
        app->q_head = (uint8_t)((app->q_head + 1u) % APP_CMD_QUEUE);
        app->q_count--;
    }
    tcu_step(&app->tcu, &in, &app->last);
    hal_pwm_set(app->last.duty);
    hal_status_indicator(app->last.state);
    app->stats.control_steps++;

    const tcu_outputs_t *o = &app->last;
    if ((o->events & TCU_EVT_COMMAND) != 0u) {
        emit_event(app, "CMD", tcu_command_name(o->cmd_type), tcu_cmd_result_name(o->cmd_result));
    }
    if ((o->events & TCU_EVT_FAULT_LATCHED) != 0u) {
        char now[3];
        char all[3];
        hex2(now, o->faults_new);
        hex2(all, o->faults_latched);
        emit_event(app, "FAULT", now, all);
    }
    if ((o->events & TCU_EVT_STATE_CHANGED) != 0u) {
        emit_event(app, "STATE", tcu_state_name(o->prev_state), tcu_state_name(o->state));
    }
    if (o->cmd_type == TCU_CMD_STATUS && o->cmd_result == TCU_CMD_RESULT_OK) {
        emit_telemetry(app);
    }
}

void app_tick(app_t *app, uint32_t elapsed)
{
    if (elapsed == 0u) {
        return;
    }
    app->stats.overruns += elapsed - 1u;
    /* Missed ticks are not replayed: a task runs once if its boundary was crossed, so the schedule
     * stays aligned to wall time and a late control step is never executed twice. */
    const uint32_t prev = app->tick;
    app->tick += elapsed;
    app->t_ms += elapsed * HAL_TICK_MS;
    app->stats.ticks++;

    rx_task(app);
    if (prev / APP_CONTROL_DIV != app->tick / APP_CONTROL_DIV) {
        control_task(app);
    }
    if (prev / APP_TELEMETRY_DIV != app->tick / APP_TELEMETRY_DIV) {
        emit_telemetry(app);
    }
}

void app_run(app_t *app)
{
    while (!hal_should_stop()) {
        app_tick(app, hal_wait_tick());
    }
}
