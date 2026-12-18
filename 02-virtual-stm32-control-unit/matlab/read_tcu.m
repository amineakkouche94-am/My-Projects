function [tel, evt] = read_tcu(file)
% READ_TCU  Parse a USART2 capture of the TCU firmware ($TCU telemetry and $EVT event frames).
%   tel.t (s), tel.raw, tel.filt, tel.sp (degC), tel.duty (%), tel.state (cellstr)
%   evt.t (s), evt.kind, evt.args (cellstr)
txt = fileread(file);
lines = regexp(txt, '\r?\n', 'split');
tel = struct('t', [], 'raw', [], 'filt', [], 'sp', [], 'duty', [], 'state', {{}});
evt = struct('t', [], 'kind', {{}}, 'args', {{}});
for i = 1:numel(lines)
  L = strtrim(lines{i});
  if isempty(L) || L(1) ~= '$', continue; end
  star = find(L == '*', 1, 'last');
  f = strsplit(L(2:star-1), ',');
  if strcmp(f{1}, 'TCU') && numel(f) == 9
    tel.t(end+1) = str2double(f{2}) / 1000;   tel.state{end+1} = f{3};
    tel.raw(end+1) = str2double(f{4});        tel.filt(end+1) = str2double(f{5});
    tel.sp(end+1) = str2double(f{6});         tel.duty(end+1) = str2double(f{7});
  elseif strcmp(f{1}, 'EVT')
    evt.t(end+1) = str2double(f{2}) / 1000;   evt.kind{end+1} = f{3};
    evt.args{end+1} = strjoin(f(4:end), ',');
  end
end
end
