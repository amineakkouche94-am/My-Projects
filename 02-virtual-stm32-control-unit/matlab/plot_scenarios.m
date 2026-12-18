% plot_scenarios.m  --  scenario figures from the QEMU captures (MATLAB / GNU Octave)
% Telemetry: results/qemu/<scenario>.uart.txt (what the firmware reported on USART2, 1 Hz)
% Plant:     results/host/<scenario>.truth.csv (the simulated block; the host and QEMU runs are byte-identical)
% Run from the project folder:  octave --no-gui matlab/plot_scenarios.m
addpath('matlab');
out = 'docs/figures';
sc = {'nominal',        'Setpoint steps 25 -> 45 -> 55 ^{\circ}C, then STOP';
      'disturbance',    'Ambient step 25 -> 35 ^{\circ}C at 250 s while regulating at 45 ^{\circ}C';
      'heater_stuck_on','Heater switch shorted at 100 s';
      'sensor_stuck',   'Sensor output frozen at 2.5 s, setpoint 60 ^{\circ}C'};
for k = 1:rows(sc)
  name = sc{k,1};
  [tel, evt] = read_tcu(sprintf('results/qemu/%s.uart.txt', name));
  T = dlmread(sprintf('results/host/%s.truth.csv', name), ',', 1, 0);   % t_ms,temp,ambient,duty,power
  fig = figure('visible', 'off', 'position', [100 100 900 600]);
  ax1 = subplot(3,1,[1 2]);
  plot(T(:,1)/1000, T(:,2), 'LineWidth', 2.5, 'Color', [0.70 0.80 0.93]); hold on; grid on;
  plot(tel.t, tel.filt, 'LineWidth', 1.2, 'Color', [0 0.447 0.741]);
  leg = {'block temperature (plant model)', 'filtered reading (firmware telemetry)'};
  if ~strcmp(name, 'heater_stuck_on')
    stairs(tel.t, tel.sp, '--', 'LineWidth', 1.0, 'Color', [0.3 0.3 0.3]); leg{end+1} = 'setpoint';
  end
  if strcmp(name, 'disturbance')
    plot(T(:,1)/1000, T(:,3), 'LineWidth', 1.2, 'Color', [0.466 0.674 0.188]); leg{end+1} = 'ambient (model input)';
  end
  if strcmp(name, 'heater_stuck_on')
    plot(xlim(), [70 70], ':', 'Color', [0.85 0.33 0.10]); plot(xlim(), [85 85], ':', 'Color', [0.64 0.08 0.18]);
    leg(end+1:end+2) = {'WARNING threshold 70 ^{\circ}C', 'OVERTEMP trip 85 ^{\circ}C'};
  end
  for e = find(strcmp(evt.kind, 'FAULT'))
    plot([evt.t(e) evt.t(e)], ylim(), 'k-.', 'LineWidth', 0.8); leg{end+1} = sprintf('FAULT %s at %.1f s', evt.args{e}, evt.t(e));
  end
  ylabel('Temperature (^{\circ}C)'); title(sprintf('%s  (scenario %s)', sc{k,2}, strrep(name, '_', '\_')));
  legend(leg, 'location', 'southeast'); legend boxoff;
  ax2 = subplot(3,1,3);
  if strcmp(name, 'heater_stuck_on')
    plot(T(:,1)/1000, T(:,5)/30*100, 'LineWidth', 2.5, 'Color', [0.93 0.80 0.70]); hold on;
  end
  stairs(tel.t, tel.duty, 'LineWidth', 1.2, 'Color', [0 0.447 0.741]); grid on; hold on;
  ylim([-5 105]); ylabel('Duty (%)'); xlabel('Time since boot (s)');
  if strcmp(name, 'heater_stuck_on'), legend({'power delivered (model)', 'commanded duty'}, 'location', 'east'); legend boxoff; end
  linkaxes([ax1 ax2], 'x'); xlim(ax1, [0 max(T(:,1))/1000]);
  print(fig, '-dpng', '-r110', sprintf('%s/octave_%s.png', out, name));
  close(fig);
  printf('%s: %d telemetry frames, %d events\n', name, numel(tel.t), numel(evt.t));
end
