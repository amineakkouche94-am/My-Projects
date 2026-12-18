% fir_response.m  --  frequency response of the 4-tap DA filter (MATLAB / GNU Octave)
% Coefficients are the ones stored in rtl/filter_pkg.vhd (A0..A3, scale 1/128).
% Run from the project folder:  octave --no-gui matlab/fir_response.m
A  = [33 85 -11 -19] / 128;
fs = 1000;                         % sample rate used in the report (Hz)
f  = linspace(0, fs/2, 1001);
w  = 2*pi*f/fs;
H  = zeros(size(w));
for k = 0:numel(A)-1
  H = H + A(k+1) * exp(-1j*w*k);
end
mag = 20*log10(abs(H));
ph  = unwrap(angle(H)) * 180/pi;
H30  = interp1(f, mag, 30);
H400 = interp1(f, mag, 400);

fig = figure('visible', 'off', 'position', [100 100 900 620]);
subplot(2,1,1);
plot(f, mag, 'LineWidth', 1.4); hold on; grid on;
plot([30 400], [H30 H400], 'o', 'MarkerSize', 7, 'MarkerFaceColor', 'auto');
text(38, H30 - 2.2, sprintf('30 Hz: %.2f dB', H30));
text(330, H400 - 2.2, sprintf('400 Hz: %.2f dB', H400));
xlim([0 fs/2]); ylim([-12 2]);
ylabel('Magnitude (dB)');
title('H(z) = (33 + 85 z^{-1} - 11 z^{-2} - 19 z^{-3}) / 128,  fs = 1 kHz');
subplot(2,1,2);
plot(f, ph, 'LineWidth', 1.4); grid on;
xlim([0 fs/2]);
xlabel('Frequency (Hz)'); ylabel('Phase (degrees)');
print(fig, '-dpng', '-r130', 'docs/figures/octave_freq_response.png');
printf('|H(30 Hz)| = %.2f dB, |H(400 Hz)| = %.2f dB\n', H30, H400);
