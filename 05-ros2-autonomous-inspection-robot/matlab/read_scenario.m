function sc = read_scenario(name)
% READ_SCENARIO  world, start, controller, localiser mode and waypoints of a scenario file
%   sc = read_scenario('S2_blocked_aisle') reads src/inspection_sim/scenarios/<name>.yaml
  txt = fileread(fullfile('src', 'inspection_sim', 'scenarios', [name '.yaml']));
  field = @(k) strtrim(regexp(txt, ['^' k ':[ \t]*([^\n]*)'], 'tokens', 'once', 'lineanchors'){1});
  sc.name = name;
  sc.world = field('world');
  sc.controller = field('controller');
  sc.start = str2num(field('start'));
  sc.waypoints = zeros(0, 2);
  tok = regexp(txt, '^waypoints:[ \t]*(\[[^\n]*\])', 'tokens', 'once', 'lineanchors');
  if ~isempty(tok)
    sc.waypoints = reshape(str2num(strrep(strrep(tok{1}, '[', ' '), ']', ' ')), 2, [])';
  end
  m = regexp(txt, 'mode:\s*(\w+)', 'tokens', 'once');
  if isempty(m), sc.mode = 'mcl'; else sc.mode = m{1}; end
end
