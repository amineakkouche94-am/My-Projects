% robot_figures.m  --  mission figures from the recorded runs (MATLAB / GNU Octave)
% Inputs: results/runs/<scenario>/seed_<n>/{timeseries.csv, obstacles_seen.csv, mission_result.json, metrics.json},
%         the known map (src/inspection_sim/maps/warehouse.pgm) and the scenario files.
% Run from the project folder:  octave --no-gui matlab/robot_figures.m
1;
addpath(fullfile(pwd, 'matlab'));
out = 'docs/figures';
blue = [0 0.447 0.741]; orange = [0.85 0.325 0.098]; green = [0.466 0.674 0.188]; grey = [0.35 0.35 0.35];
copper = [0.78 0.40 0.16];

% known map: 5 cm cells, origin (-0.15, -0.15)
M = double(imread(fullfile('src', 'inspection_sim', 'maps', 'warehouse.pgm'))) / 255;
res = 0.05; ox = -0.15; oy = -0.15;
xs = ox + res * ((1:columns(M)) - 0.5); ys = oy + res * ((1:rows(M)) - 0.5);
shade = flipud(1 - 0.45 * (M < 0.5));     % PGM rows run top-down

function d = ts(run)
  d = dlmread(fullfile(run, 'timeseries.csv'), ',', 1, 0);
end

names = {'S1_open_inspection', 'S2_blocked_aisle', 'S3_closed_bay', 'S4_odom_fault_mcl', ...
         'S5_odom_fault_dead_reckoning', 'S6_teleop_baseline'};
titles = {'S1 open warehouse', 'S2 blocked aisle', 'S3 closed bay', 'S4 odometry fault, MCL', ...
          'S5 odometry fault, dead reckoning', 'S6 scripted teleop (open loop)'};

% 1. ground-truth paths, seed 1 of every scenario, on the known map
fig = figure('visible', 'off', 'position', [0 0 1150 640]);
for k = 1:6
  sc = read_scenario(names{k}); run = fullfile('results', 'runs', names{k}, 'seed_1');
  r = floor((k - 1) / 3); c = mod(k - 1, 3);
  axes('position', [0.045 + c * 0.325, 0.55 - r * 0.47, 0.29, 0.37]);
  imagesc(xs, ys, shade, [0 1]); colormap(gray); axis xy equal; hold on;
  for b = unmapped_boxes(sc.world)'
    rectangle('Position', [b(1) - b(3)/2, b(2) - b(4)/2, b(3), b(4)], 'FaceColor', [0.93 0.78 0.62], ...
              'EdgeColor', copper, 'LineWidth', 1.2);
  end
  d = ts(run);
  plot(d(:, 2), d(:, 3), 'Color', blue, 'LineWidth', 1.4);
  if strcmp(sc.controller, 'navigation') && strcmp(sc.mode, 'odom')
    plot(d(:, 5), d(:, 6), '--', 'Color', orange, 'LineWidth', 1.2);
  end
  obs = fullfile(run, 'obstacles_seen.csv');
  if exist(obs, 'file')
    o = dlmread(obs, ',', 1, 0);
    if ~isempty(o), plot(o(:, 1), o(:, 2), '.', 'Color', 'k', 'MarkerSize', 4); end
  end
  for w = 1:rows(sc.waypoints)
    plot(sc.waypoints(w, 1), sc.waypoints(w, 2), 'o', 'MarkerSize', 9, 'MarkerFaceColor', 'w', ...
         'MarkerEdgeColor', green, 'LineWidth', 1.5);
    text(sc.waypoints(w, 1), sc.waypoints(w, 2), num2str(w), 'HorizontalAlignment', 'center', 'FontSize', 7);
  end
  plot(sc.start(1), sc.start(2), 's', 'MarkerSize', 6, 'MarkerFaceColor', 'k', 'MarkerEdgeColor', 'k');
  res_ = jsondecode(fileread(fullfile(run, 'mission_result.json')));
  if isfield(res_, 'reached')
    sub = sprintf('reported %d/%d', res_.reached, res_.waypoints);
    met = fullfile(run, 'metrics.json');
    if exist(met, 'file')
      mt = jsondecode(fileread(met));
      if isfield(mt, 'waypoints_visited_gt'), sub = sprintf('%s, true %d/%d', sub, mt.waypoints_visited_gt, res_.waypoints); end
    end
    sub = sprintf('%s, replans %d', sub, res_.replans);
  else
    sub = sprintf('end error %.2f m', res_.end_position_error_m);
  end
  title({titles{k}, sub}, 'FontSize', 9); xlim([-0.3 14.3]); ylim([-0.3 10.3]); set(gca, 'FontSize', 7);
  if k > 3, xlabel('x (m)'); end
  if k == 1 || k == 4, ylabel('y (m)'); end
end
print(fig, '-dpng', '-r110', [out '/octave_trajectories.png']); close(fig);

% 2. localisation error against ground truth, seed 1 (log scale)
fig = figure('visible', 'off', 'position', [0 0 900 360]);
cases = {'S1_open_inspection', 'S1 MCL, no fault'; 'S4_odom_fault_mcl', 'S4 MCL, odometry fault'; ...
         'S5_odom_fault_dead_reckoning', 'S5 dead reckoning, odometry fault'};
cols = [blue; orange; green];
for k = 1:3
  d = ts(fullfile('results', 'runs', cases{k, 1}, 'seed_1'));
  ok = ~isnan(d(:, 5)); t = d(ok, 1) - d(find(ok, 1), 1);
  e = hypot(d(ok, 5) - d(ok, 2), d(ok, 6) - d(ok, 3));
  semilogy(t, max(e, 1e-3), 'Color', cols(k, :), 'LineWidth', 1.4); hold on;
end
grid on; ylim([0.003 20]); set(gca, 'YTick', [0.01 0.1 1 10], 'YTickLabel', {'0.01', '0.1', '1', '10'});
xlabel('Time since start (s, simulation time)'); ylabel('Position error (m, log scale)');
title('Localisation error against Gazebo ground truth (seed 1)');
legend(cases(:, 2), 'location', 'northwest', 'orientation', 'horizontal'); legend boxoff;
print(fig, '-dpng', '-r110', [out '/octave_localisation_error.png']); close(fig);

% 3. open-loop teleop baseline, three seeds
sc = read_scenario('S6_teleop_baseline');
side = str2num(regexp(fileread(fullfile('src', 'inspection_sim', 'scenarios', 'S6_teleop_baseline.yaml')), ...
                      'side:\s*([0-9.]+)', 'tokens', 'once'){1});
x0 = sc.start(1); y0 = sc.start(2);
fig = figure('visible', 'off', 'position', [0 0 560 640]);
axes('position', [0.13 0.25 0.8 0.67]);
plot([x0 x0 + side x0 + side x0 x0], [y0 y0 y0 + side y0 + side y0], '--', 'Color', grey, 'LineWidth', 1.2); hold on;
runs = dir(fullfile('results', 'runs', 'S6_teleop_baseline', 'seed_*')); ends = [];
for k = 1:numel(runs)
  rd = fullfile(runs(k).folder, runs(k).name); d = ts(rd);
  plot(d(:, 2), d(:, 3), 'Color', blue, 'LineWidth', 1.2);
  r = jsondecode(fileread(fullfile(rd, 'mission_result.json'))); ends(end + 1, :) = r.end_ground_truth(1:2)';
end
spread = 0;
for a = 1:rows(ends), for b = 1:rows(ends), spread = max(spread, hypot(ends(a, 1) - ends(b, 1), ends(a, 2) - ends(b, 2))); end, end
plot(x0, y0, 's', 'MarkerSize', 7, 'MarkerFaceColor', 'k', 'MarkerEdgeColor', 'k');
plot(ends(1, 1), ends(1, 2), 'x', 'MarkerSize', 9, 'LineWidth', 1.8, 'Color', 'k');
axis equal; grid on; xlabel('x (m)'); ylabel('y (m)');
title('S6 open-loop command replay: two laps of a 1.8 m square');
legend({'commanded square (nominal)', sprintf('ground truth, seeds 1-%d (ends within %.1f cm)', numel(runs), 100 * spread)}, ...
       'location', 'southoutside'); legend boxoff;
set(findobj(fig, 'tag', 'legend'), 'position', [0.13 0.02 0.8 0.08]);
print(fig, '-dpng', '-r110', [out '/octave_teleop_baseline.png']); close(fig);
