% plc_figures.m  --  trend and timing figures from the scenario evidence (MATLAB / GNU Octave)
% Inputs: results/scenarios/<scenario>/timeline.csv and events.json, results/scenario_summary.json
% Run from the project folder:  octave --no-gui matlab/plc_figures.m
addpath(fullfile(pwd, 'matlab'));
out = 'docs/figures';
blue = [0 0.447 0.741]; orange = [0.85 0.325 0.098]; green = [0.466 0.674 0.188]; grey = [0.35 0.35 0.35];
codes = [0 1 2 3 4 5 9]; names = {'STOPPED', 'IDLE', 'OPEN VALVE', 'TRANSFER', 'STOP PUMP', 'CLOSE VALVE', 'TRIP'};
stepidx = @(s) arrayfun(@(v) ifelse_nan(find(codes == v, 1)), s);

% S01 automatic cycle
[S, ev] = read_timeline('S01_auto_cycle');
fig = figure('visible', 'off', 'position', [0 0 900 880]);
subplot(8,1,[1 2 3]); plot(S.t, S.lvl101_true, 'LineWidth', 1.3, 'Color', blue); hold on; grid on;
plot(S.t, S.lvl201_true, 'LineWidth', 1.3, 'Color', orange);
for y = [80 30 40], plot([S.t(1) S.t(end)], [y y], '--', 'Color', grey, 'HandleVisibility', 'off'); end
text(S.t(end), 82, 'T-201 stop 80 % ', 'HorizontalAlignment', 'right', 'FontSize', 8);
text(S.t(end), 32, 'T-201 start 30 % ', 'HorizontalAlignment', 'right', 'FontSize', 8);
text(S.t(end), 42, 'T-101 refill on 40 % ', 'HorizontalAlignment', 'right', 'FontSize', 8);
ylim([0 100]); ylabel('Level (%)'); legend({'T-101 (feed)', 'T-201 (day tank)'}, 'location', 'northwest'); legend boxoff;
title('S01 automatic cycle: two fills, refill, consumer draw, orderly STOP');
subplot(8,1,[4 5]); stairs(S.t, stepidx(S.STATE), 'LineWidth', 1.4, 'Color', 'k'); grid on;
set(gca, 'YTick', 1:7, 'YTickLabel', names, 'FontSize', 8); ylim([0.5 7.5]); title('PLC sequence step (%MW10)');
subplot(8,1,[6 7 8]); gantt_rows(S.t, {S.pump_running, S.coil_XV102_OPEN, S.coil_XV101_OPEN, S.coil_XV201_OPEN}, ...
  {'P-101 running', 'XV-102 cmd', 'XV-101 cmd', 'XV-201 cmd'}, 0, blue);
title('Field outputs at the remote I/O station'); xlabel('Time since the I/O station started (s)');
ax = findobj(fig, 'type', 'axes', '-not', 'tag', 'legend'); linkaxes(ax, 'x'); xlim(ax(1), [S.t(1) S.t(end)]);
print(fig, '-dpng', '-r110', [out '/octave_auto_cycle.png']); close(fig);

% S06 emergency stop
[S, ev] = read_timeline('S06_estop'); t0 = event_time(ev, 'E-stop pressed');
m = S.t >= t0 - 1 & S.t <= t0 + 3; T = S.t(m);
estop = double(bitand(S.INPUTS(m), 1) == 0);
fig = figure('visible', 'off', 'position', [0 0 900 470]);
subplot(3,1,1); stairs(T - t0, stepidx(S.STATE(m)), 'LineWidth', 1.6, 'Color', 'k'); hold on; grid on;
set(gca, 'YTick', [4 7], 'YTickLabel', {'TRANSFER', 'TRIP'}); ylim([3.4 7.6]); plot([0 0], ylim(), 'Color', orange, 'LineWidth', 1.2);
title('S06 emergency stop during transfer (t = 0: E-stop pressed at the plant)');
subplot(3,1,[2 3]); gantt_rows(T, {estop, S.pump_running(m), S.coil_P101_RUN(m), S.coil_XV102_OPEN(m), S.coil_BEACON(m)}, ...
  {'E-stop input', 'P-101 running', 'P-101 cmd', 'XV-102 cmd', 'beacon'}, t0, blue);
plot([0 0], ylim(), 'Color', orange, 'LineWidth', 1.2); xlabel('Time relative to the E-stop press (s), 100 ms samples');
ax = findobj(fig, 'type', 'axes', '-not', 'tag', 'legend'); linkaxes(ax, 'x'); xlim(ax(1), [-1 3]);
print(fig, '-dpng', '-r110', [out '/octave_estop.png']); close(fig);

% S07 remote I/O link lost
[S, ev] = read_timeline('S07_comm_loss_io'); td = event_time(ev, 'link down'); tu = event_time(ev, 'link restored');
m = S.t >= td - 2 & S.t <= tu + 4; T = S.t(m);
fig = figure('visible', 'off', 'position', [0 0 900 340]);
gantt_rows(T, {double(T < td | T >= tu), double(bitand(S.MODE(m), 8) > 0), S.watchdog(m), S.pump_running(m), double(S.STATE(m) == 9)}, ...
  {'I/O link up', 'PLC comm\_ok', 'station watchdog', 'P-101 running', 'PLC trip latched'}, td, blue);
plot([0 0], ylim(), 'Color', orange, 'LineWidth', 1.2); plot([tu - td, tu - td], ylim(), 'Color', green, 'LineWidth', 1.2);
xlim([-2, tu - td + 4]); title(sprintf('S07 remote I/O link lost at t = 0, restored at t = %.1f s', tu - td));
xlabel('Time relative to the link loss (s); the trip stays latched until RESET');
print(fig, '-dpng', '-r110', [out '/octave_comm_loss.png']); close(fig);

% S14 frozen level transmitter, independent high-high switch
[S, ev] = read_timeline('S14_lt201_stuck_lshh'); ti = event_time(ev, 'inject lt_stuck');
m = S.t >= ti - 3; T = S.t(m) - ti;
fig = figure('visible', 'off', 'position', [0 0 900 500]);
subplot(3,1,[1 2]); plot(T, S.lvl201_true(m), 'LineWidth', 1.3, 'Color', orange); hold on; grid on;
plot(T, S.LVL201(m) / 10, 'LineWidth', 1.3, 'Color', blue); plot([T(1) T(end)], [95 95], '--', 'Color', grey);
text(T(end), 96.5, 'LSHH-201 switch point 95 % ', 'HorizontalAlignment', 'right', 'FontSize', 8);
ylim([60 102]); ylabel('Level (%)'); legend({'T-201 true level (model)', 'LT-201 as seen by the PLC (frozen)'}, 'location', 'southeast'); legend boxoff;
title('S14 frozen transmitter near the top: the independent switch stops the pump');
subplot(3,1,3); gantt_rows(S.t(m), {S.pump_running(m), double(S.STATE(m) == 9)}, {'P-101 running', 'PLC trip latched'}, ti, blue);
xlabel('Time since LT-201 froze (s)');
ax = findobj(fig, 'type', 'axes', '-not', 'tag', 'legend'); linkaxes(ax, 'x'); xlim(ax(1), [T(1) T(end)]);
print(fig, '-dpng', '-r110', [out '/octave_lshh_backup.png']); close(fig);

% detection and reaction times
J = jsondecode(fileread('results/scenario_summary.json')); M = struct();
for i = 1:numel(J.outcomes)
  o = J.outcomes(i); if iscell(J.outcomes), o = J.outcomes{i}; end
  M.(o.name) = o.measurements;
end
it = {'E-stop: pump power removed', M.S06_estop.estop_to_pump_off_s, 0.0, 0.25;
      'E-stop: PLC trip visible', M.S06_estop.estop_to_plc_trip_s, 0.0, 0.5;
      'overload: PLC trip visible', M.S10_pump_overload.overload_detect_s, 0.0, 0.5;
      'LT-101 loop break: trip', M.S15_lt101_wire_break.lt_fault_detect_s, 0.0, 0.5;
      'I/O link lost: PLC COMM trip', M.S07_comm_loss_io.comm_loss_detect_s, 1.0, 1.5;
      'I/O link lost: station watchdog', M.S07_comm_loss_io.station_watchdog_s, 1.0, 1.5;
      'PLC power loss: pump stopped', M.S08_restart.powerloss_to_pump_off_s, 1.0, 1.5;
      'pump no feedback: trip', M.S09_pump_no_start.pump_feedback_detect_s, 2.0, 2.6;
      'XV-102 not open: trip', M.S11_xv102_stuck_closed.xv102_detect_s, 3.0, 3.6};
n = rows(it); v = cell2mat(it(:,2)); cfg = cell2mat(it(:,3)); bnd = cell2mat(it(:,4));
fig = figure('visible', 'off', 'position', [0 0 900 430]);
barh(1:n, v, 0.55, 'FaceColor', blue, 'EdgeColor', blue); hold on; grid on;
plot(cfg, 1:n, 'k|', 'MarkerSize', 16, 'LineWidth', 2); plot(bnd, 1:n, 'd', 'MarkerSize', 6, 'MarkerFaceColor', orange, 'Color', orange);
for i = 1:n, text(max(v(i), bnd(i)) + 0.08, i, sprintf('%.2f s', v(i)), 'FontSize', 8); end
set(gca, 'YTick', 1:n, 'YTickLabel', it(:,1), 'YDir', 'reverse'); xlim([0 4]); ylim([0.4 n + 0.6]);
xlabel('Time from the fault at the plant to the reaction (s)');
title('Detection and reaction times measured in the scenarios');
legend({'measured', 'configured timer', 'acceptance bound'}, 'location', 'northeast');
print(fig, '-dpng', '-r110', [out '/octave_latency.png']); close(fig);
disp('figures written to docs/figures');
