function B = unmapped_boxes(variant)
% UNMAPPED_BOXES  [cx cy sx sy] of the boxes that exist in Gazebo but not in the robot's map
%   read from src/inspection_sim/worlds_src/warehouse.yaml, section "variants"
  txt = fileread(fullfile('src', 'inspection_sim', 'worlds_src', 'warehouse.yaml'));
  txt = txt(strfind(txt, 'variants:'):end);
  blk = regexp(txt, ['(?m)^\s+' variant ':(.*?)(?=^\s+\w+:\s*(\[\]|$)|\Z)'], 'tokens', 'once');
  B = zeros(0, 4);
  if isempty(blk), return; end
  rows = regexp(blk{1}, 'center:\s*\[([^\]]+)\],\s*size:\s*\[([^\]]+)\]', 'tokens');
  for k = 1:numel(rows)
    B(end + 1, :) = [str2num(rows{k}{1}) str2num(rows{k}{2})];
  end
end
