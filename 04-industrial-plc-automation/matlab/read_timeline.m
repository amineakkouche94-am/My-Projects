function [S, ev] = read_timeline(name)
% READ_TIMELINE  100 ms timeline of a scenario (PLC registers, I/O station coils, plant model) and its events.
%   S.<column> numeric vectors (True/False -> 1/0, empty -> NaN); ev.rig / ev.io_station: {time, text} pairs
d = fullfile('results', 'scenarios', name);
L = strsplit(fileread(fullfile(d, 'timeline.csv')), "\n");
L = L(~cellfun(@isempty, L));
hdr = strsplit(L{1}, ',');
M = nan(numel(L) - 1, numel(hdr));
for i = 2:numel(L)
  f = strsplit(L{i}, ',');
  f = strrep(strrep(f, 'True', '1'), 'False', '0');
  v = str2double(f);
  M(i-1, 1:numel(v)) = v;
end
for k = 1:numel(hdr), S.(hdr{k}) = M(:, k); end
ev = jsondecode(fileread(fullfile(d, 'events.json')));
end
