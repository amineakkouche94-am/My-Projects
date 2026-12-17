/* tcu_sim.c -- host closed-loop simulation: runs one scenario through app + tcu_core + virtual world
 * and writes the UART frames to stdout, byte for byte what the QEMU image sends on USART2.
 * Usage: tcu_sim <scenario> [--truth FILE]   |   tcu_sim --list
 * --truth writes the plant's true temperature, ambient, PWM register duty and delivered heater power
 * every control period (CSV),
 * information that the firmware cannot see and that is used only for plots. */
#include <stdio.h>
#include <string.h>

#include "app.h"
#include "hal.h"
#include "hal_host.h"
#include "vworld.h"

int main(int argc, char **argv)
{
    if (argc >= 2 && strcmp(argv[1], "--list") == 0) {
        for (uint32_t i = 0u; i < vw_scenario_count; i++) {
            printf("%-16s %s\n", vw_scenarios[i].name, vw_scenarios[i].summary);
        }
        return 0;
    }
    if (argc < 2) {
        fprintf(stderr, "usage: tcu_sim <scenario> [--truth FILE] | --list\n");
        return 2;
    }
    const vw_scenario_t *sc = vworld_find_scenario(argv[1]);
    if (sc == NULL || sc->duration_ms == 0u) {
        fprintf(stderr, "unknown or non-terminating scenario: %s\n", argv[1]);
        return 2;
    }
    FILE *truth = NULL;
    if (argc >= 4 && strcmp(argv[2], "--truth") == 0) {
        truth = fopen(argv[3], "w");
        if (truth == NULL) {
            perror(argv[3]);
            return 2;
        }
        fprintf(truth, "t_ms,temp_true_c,ambient_c,duty_register,power_w\n");
    }

    static vworld_t world;
    static app_t app;
    vw_params_t params;
    tcu_config_t cfg;
    vworld_default_params(&params);
    vworld_init(&world, &params, sc);
    tcu_config_default(&cfg);
    hal_host_attach(&world, stdout);
    hal_init();
    app_init(&app, &cfg);
    app_boot(&app, sc->name);
    while (!hal_should_stop()) {
        app_tick(&app, hal_wait_tick());
        if (truth != NULL && app.tick % APP_CONTROL_DIV == 0u) {
            fprintf(truth, "%u,%.4f,%.2f,%.3f,%.3f\n", (unsigned)world.t_ms, (double)world.temp_c,
                    (double)world.ambient_c, (double)world.duty_applied, (double)world.power_w);
        }
    }
    if (truth != NULL) {
        fclose(truth);
    }
    fprintf(stderr,
            "scenario=%s ticks=%u overruns=%u steps=%u frames=%u dropped=%u cmd_rx=%u cmd_bad=%u busy=%u "
            "script_overflow=%u temp_max=%.2f\n",
            sc->name, (unsigned)app.stats.ticks, (unsigned)app.stats.overruns, (unsigned)app.stats.control_steps,
            (unsigned)app.stats.frames_tx, (unsigned)app.stats.frames_dropped, (unsigned)app.stats.cmd_rx,
            (unsigned)app.stats.cmd_bad, (unsigned)app.stats.cmd_busy, (unsigned)world.script_overflow,
            (double)world.temp_max_c);
    return 0;
}
