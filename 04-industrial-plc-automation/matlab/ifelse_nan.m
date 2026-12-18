function r = ifelse_nan(x)
% IFELSE_NAN  x, or NaN when x is empty (used to map sequence codes to plot rows)
if isempty(x), r = NaN; else, r = x; end
end
