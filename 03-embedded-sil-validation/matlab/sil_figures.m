% sil_figures.m  --  report figures from the SIL results (MATLAB / GNU Octave)
% Inputs: results/scenarios/<name>.csv.gz (100 ms traces) and results/sensitivity/*.csv
% Run from the project folder:  octave --no-gui matlab/sil_figures.m
1;
addpath(fullfile(pwd, "matlab"));
function T = trace(name)
  tmp = tempname(); mkdir(tmp);
  gunzip(sprintf('results/scenarios/%s.csv.gz', name), tmp);
  f = fullfile(tmp, [name '.csv']);
  hdr = strsplit(strtrim(fgetl(fopen(f))), ',');  fclose('all');
  M = dlmread(f, ',', 1, 0);
  for k = 1:numel(hdr), T.(hdr{k}) = M(:,k); end
  delete(f); rmdir(tmp);
end
function temp_lines(T, t0, t1, sp)
  m = T.t_s >= t0 & T.t_s <= t1;
  plot(T.t_s(m), T.block_c(m), 'LineWidth', 3, 'Color', [0.70 0.80 0.93]); hold on; grid on;
  plot(T.t_s(m), T.filt_c(m), 'LineWidth', 1.1, 'Color', [0 0.447 0.741]);
  if sp, plot(T.t_s(m), T.setpoint_c(m), '--', 'Color', [0.3 0.3 0.3]); end
  ylabel('Temperature (^{\circ}C)'); xlim([t0 t1]);
end
function mark(x, txt, yfrac)
  yl = ylim(); plot([x x], yl, 'k:', 'HandleVisibility', 'off'); text(x, yl(1) + yfrac*diff(yl), [' ' txt], 'FontSize', 8);
end
function save_fig(fig, name)
  print(fig, '-dpng', '-r110', ['docs/figures/' name '.png']); close(fig); printf('docs/figures/%s.png\n', name);
end
blue = [0 0.447 0.741]; orange = [0.85 0.325 0.098]; green = [0.466 0.674 0.188];

% 1. setpoint tracking
T = trace('reference_tracking');
fig = figure('visible', 'off', 'position', [0 0 900 620]);
subplot(3,1,[1 2]); temp_lines(T, 0, max(T.t_s), true); ylim([22 68]);
title('Setpoint profile 45 / 55 / 40 / 60 ^{\circ}C (scenario reference\_tracking)');
legend({'block (plant model)', 'filtered reading (controller)', 'setpoint'}, 'location', 'northwest'); legend boxoff;
mark(550, 'F-1: slow approach from above', 0.05);
subplot(3,1,3); plot(T.t_s, T.duty_cmd, 'Color', blue); hold on; grid on;
plot(T.t_s, T.integral, 'LineWidth', 1.4, 'Color', green); ylim([-0.05 1.12]); xlim([0 max(T.t_s)]);
ylabel('Fraction of full power'); xlabel('Time (s)'); legend({'duty command', 'PI integral term'}, 'location', 'northeast'); legend boxoff;
save_fig(fig, 'octave_tracking');

% 2. fault detection, four scenarios
P = {'sensor_dropout_persistent', 195, 206, 'Conversions stop at 200 s -> STALE', 200;
     'sensor_stuck_heating', 0, 120, 'Reading frozen at 2.5 s -> NO\_RESPONSE', 2.5;
     'heater_stuck_on', 150, 600, 'Heater switch shorted at 200 s -> OVERTEMP', 200;
     'reset_recovery', 180, 450, 'Open sensor, RESET refused, repair, restart', 200};
fig = figure('visible', 'off', 'position', [0 0 980 680]);
for k = 1:rows(P)
  subplot(2,2,k); T = trace(P{k,1}); temp_lines(T, P{k,2}, P{k,3}, false);
  title(P{k,4}, 'FontSize', 9); xlabel('Time (s)');
  i = find(T.faults_latched > 0 & T.t_s >= P{k,5}, 1);
  if k < 4
    mark(P{k,5}, 'fault injected', 0.88);
    if ~isempty(i), mark(T.t_s(i), sprintf('latched (+%.1f s)', T.t_s(i) - P{k,5}), 0.06); end
  else
    for tc = [200 210 220 230], mark(tc, '', 0); end
    yl = ylim(); text(255, yl(1) + 0.12*diff(yl), {'200 s open, latched 200.2 s', '210 s RESET refused', '220 s repaired', '230 s RESET OK, 231 s START'}, 'FontSize', 8);
  end
  if k == 1, ylim([43.5 46.5]); legend({'block (plant model)', 'filtered reading'}, 'location', 'southwest'); legend boxoff; end
end
save_fig(fig, 'octave_faults');

% 3. frozen reading while regulating (not detected)
T = trace('sensor_stuck_regulating');
fig = figure('visible', 'off', 'position', [0 0 900 380]);
temp_lines(T, 200, 900, true); m = T.t_s >= 200;
plot(T.t_s(m), T.ambient_c(m), 'Color', green, 'LineWidth', 1.1);
title('Reading frozen at 300 s while regulating, ambient -10 K at 400 s: not detected'); xlabel('Time (s)');
mark(300, 'sensor frozen', 0.5); mark(400, 'ambient 25 -> 15 ^{\circ}C', 0.62);
legend({'block (plant model)', 'filtered reading', 'setpoint', 'ambient (model input)'}, 'location', 'east'); legend boxoff;
save_fig(fig, 'octave_stuck_regulating');

% 4. one-at-a-time sensitivity (tornado)
fid = fopen('results/sensitivity/oat.csv'); fgetl(fid);
C = textscan(fid, '%s %f %f %f %f %f %f %f %f', 'Delimiter', ','); fclose(fid);
names = C{1}; fac = C{2}; settle = C{5}; dpk = C{7};
par = unique(names(2:end), 'stable'); n = numel(par);
labels = regexprep(regexprep(par, 'R_(\w+)', 'R_{$1}'), 'tau_s', '\\tau_s');
fig = figure('visible', 'off', 'position', [0 0 980 380]);
metrics = {settle, 'Step settling \pm0.5 K (s)', 120; dpk, 'Disturbance peak (K)', 2.0};
for s = 1:2
  subplot(1,2,s); v = metrics{s,1}; base = v(1); hold on; grid on;
  for i = 1:n
    idx = find(strcmp(names, par{i}));
    for j = 1:2
      c = blue; if j == 2, c = orange; end
      x = v(idx(j)); rectangle('Position', [min(base,x), i-0.27, abs(x-base)+eps, 0.54], 'FaceColor', c, 'EdgeColor', c);
      text(x, i, sprintf(' x%g ', fac(idx(j))), 'FontSize', 7, 'HorizontalAlignment', ifelse_(x >= base, 'left', 'right'));
    end
  end
  plot([base base], [0.4 n+0.6], 'k-'); plot([metrics{s,3} metrics{s,3}], [0.4 n+0.6], 'k--');
  set(gca, 'YDir', 'reverse', 'YTick', 1:n, 'YTickLabel', ifelse_(s == 1, labels, {})); ylim([0.4 n+0.6]);
  xlabel(metrics{s,2});
end
subplot(1,2,1); xlim([40 165]); title('One-at-a-time variation (blue: low, orange: high factor)');
subplot(1,2,2); xlim([0.9 2.2]);
save_fig(fig, 'octave_tornado');

% 5. false-alarm time of the rate check under noise
N = dlmread('results/sensitivity/noise_false_alarm.csv', ',', 1, 0);
g = linspace(8, 22, 200); th = 0.1 ./ erfc(5 ./ (2*g/10)) + 0.1;
fig = figure('visible', 'off', 'position', [0 0 820 420]);
semilogy(g, th, 'LineWidth', 1.4, 'Color', blue); hold on; grid on;
h = errorbar(N(:,1), N(:,5), N(:,6), 'o'); set(h, 'Color', orange, 'MarkerFaceColor', orange);
xlabel('Sensor noise (mV RMS), 10 mV = 1 K'); ylabel('Mean time to a false RATE fault (s)');
title('Rate check (5 K per sample) under white sensor noise');
legend({'theory: 0.1 s / erfc(5 K / 2\sigma) + 0.1 s', 'SIL: mean of 20 seeds \pm standard error'}, 'location', 'northeast'); legend boxoff;
save_fig(fig, 'octave_noise_alarm');

% 6. Monte Carlo
M = dlmread('results/sensitivity/monte_carlo.csv', ',', 1, 0);
r = M(:,3) / 2.5; st = M(:,12); ok = M(:,16) == 1;
fig = figure('visible', 'off', 'position', [0 0 820 420]);
plot(r(ok), st(ok), 'o', 'MarkerSize', 4, 'MarkerFaceColor', blue, 'Color', blue); hold on; grid on;
plot(r(~ok), st(~ok), '^', 'MarkerSize', 5, 'MarkerFaceColor', orange, 'Color', orange);
plot([0.75 1.25], [120 120], 'k--'); text(1.19, 123, 'settling limit 120 s', 'FontSize', 8, 'HorizontalAlignment', 'right');
xlabel('Loss resistance R_{ba} / nominal'); ylabel('Step settling \pm0.5 K (s)'); xlim([0.78 1.22]);
title(sprintf('Monte Carlo, %d plants (C, R_{ba} \\pm20 %%, R_{hb} \\pm50 %%, \\tau_s 1-6 s, supply \\pm10 %%, sensor errors)', rows(M)), 'FontSize', 9);
legend({sprintf('meets REQ-TCU-17 (%d)', sum(ok)), sprintf('does not (%d)', sum(~ok))}, 'location', 'northeast'); legend boxoff;
save_fig(fig, 'octave_monte_carlo');
