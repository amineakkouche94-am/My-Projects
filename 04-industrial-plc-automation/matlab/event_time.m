function t = event_time(ev, text)
% EVENT_TIME  time of the first rig or I/O-station event whose text contains TEXT
t = NaN;
for src = {'rig', 'io_station'}
  E = ev.(src{1});
  for i = 1:numel(E)
    row = E{i};
    if ~isempty(strfind(row{2}, text)), t = row{1}; return; end
  end
end
end
