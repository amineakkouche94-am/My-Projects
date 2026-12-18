function gantt_rows(t, signals, labels, t0, col)
% GANTT_ROWS  on/off signals as horizontal bars, one row per signal (time axis relative to t0)
hold on;
for i = 1:numel(signals)
  on = signals{i} > 0.5; on(isnan(signals{i})) = false;
  d = diff([0; on(:); 0]); s = find(d == 1); e = find(d == -1) - 1;
  for j = 1:numel(s)
    x0 = t(s(j)) - t0; x1 = t(min(e(j) + 1, numel(t))) - t0;
    rectangle('Position', [x0, i - 0.32, max(x1 - x0, 1e-3), 0.64], 'FaceColor', col, 'EdgeColor', col);
  end
end
set(gca, 'YTick', 1:numel(signals), 'YTickLabel', labels, 'YDir', 'reverse'); ylim([0.4 numel(signals) + 0.6]);
grid on; box on;
end
