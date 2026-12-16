%% Plot Doppler from the Pluto+ walking test
clear;
clc;

% Paths relative to this script; works from any current folder.
dataDir = fullfile(fileparts(mfilename('fullpath')), '..', 'data');
file = fullfile(dataDir, 'rx_file.bin');
% Seconds from the beginning of the capture: segment start, walk start,
% walk stop, segment end. Row 1: Nulled; row 2: TX1 only.
times = readmatrix(fullfile(dataDir, 'walking_times.csv'), 'NumHeaderLines', 1);
assert(isequal(size(times), [2 4]) && all(isfinite(times(:))), ...
    'Fill data/walking_times.csv with the original logged timestamps.');

labels = {'Nulled', 'TX1 only'};
fs = 1e6;
fPilot = 100e3;
fsDoppler = 1000;
bytesPerSample = 8;  % One float32 I and one float32 Q

fileInfo = dir(file);
assert(isscalar(fileInfo) && ~fileInfo.isdir, ...
    'Set file to the path of your saved GNU Radio capture.');
assert(all(isfinite(times(:))) && all(times(:,1) >= 0) && ...
    all(all(diff(times, 1, 2) > 0)), ...
    'Enter four increasing times for each trial.');
assert(max(times(:,4)) <= floor(fileInfo.bytes/bytesPerSample)/fs, ...
    'One of the trial end times is beyond the end of the capture.');

fid = fopen(file, 'rb', 'ieee-le');
assert(fid ~= -1, 'Could not open the capture.');
closeFile = onCleanup(@() fclose(fid));

windowLength = fsDoppler;        % 1-second window, 1 Hz FFT bins
overlap = round(0.8*windowLength);
plotData = cell(2,1);
timeAxes = cell(2,1);
frequencyAxes = cell(2,1);
displayValues = cell(2,1);

motionIncrease_dB = nan(2,1);
relativeMotion = cell(2,1);
dcPower_dB = cell(2,1);
dcBackground = nan(2,1);

for k = 1:2
    firstSample = round(times(k,1)*fs);
    endSample = round(times(k,4)*fs);
    nSamples = endSample - firstSample;

    assert(fseek(fid, bytesPerSample*firstSample, 'bof') == 0, ...
        'Could not seek to trial %d.', k);
    iq = fread(fid, [2 nSamples], 'single=>single');
    assert(numel(iq) == 2*nSamples, 'Trial %d was incomplete.', k);

    rx = complex(iq(1,:), iq(2,:)).';
    clear iq;

    % Shift the +100 kHz pilot to 0 Hz.
    % At 1 MS/s the mixing sequence repeats every 10 samples.
    n = mod(firstSample + (0:nSamples-1).', 10);
    baseband = rx .* single(exp(-1j*2*pi*(fPilot/fs)*n));
    clear n rx;

    % Anti-alias filter and reduce the sample rate to 1 kHz.
    slow = resample(baseband, 1, fs/fsDoppler);
    clear baseband;

    [~, f, t, psd] = spectrogram(slow, hann(windowLength,'periodic'), ...
        overlap, windowLength, fsDoppler, 'centered', 'psd');

    % Use -25 to -7 Hz and +7 to +25 Hz.
    % This leaves out the 0 Hz pilot and the persistent lines near +/-5 Hz.
    band = abs(f) >= 7 & abs(f) <= 25;
    df = fsDoppler / windowLength;

    % Add up power across the selected frequencies for each time window.
    bandPower = sum(double(psd(band,:)), 1) * df;
    t = t(:).';  % Match the row shape of bandPower

    % Convert the walk markers to time relative to this panel.
    walkStart = times(k,2) - times(k,1);
    walkStop  = times(k,3) - times(k,1);
    halfWindow = windowLength / (2*fsDoppler);

    % Only use windows fully inside the pre-walk or walking interval.
    before = t + halfWindow <= walkStart;
    during = t - halfWindow >= walkStart & t + halfWindow <= walkStop;

    assert(any(before) && any(during), ...
        'Trial %d needs at least one full window before and during the walk.', k);

    beforePower = mean(bandPower(before));
    duringPower = mean(bandPower(during));

    motionIncrease_dB(k) = 10*log10(duringPower / beforePower);
    relativeMotion{k} = 10*log10(bandPower / beforePower);
    dcPower = sum(double(psd(abs(f) <= 2,:)), 1) * df;
    dcBackground(k) = mean(dcPower(before));
    dcPower_dB{k} = 10*log10(max(dcPower, realmin));

    shown = abs(f) <= 40;
    fShown = f(shown);
    plotData{k} = 10*log10(double(psd(shown,:)) + realmin);
    frequencyAxes{k} = fShown;
    timeAxes{k} = t - walkStart;

    % Pick a shared color scale from off-zero bins so the large
    % TX1-only pilot does not wash out the walking signal.
    offZero = abs(fShown) >= 3;
    displayValues{k} = plotData{k}(offZero,:);
end

results = table(labels(:), motionIncrease_dB, ...
    'VariableNames', {'Mode', 'WalkAboveBackground_dB'});
disp(results);
fprintf('Motion contrast improvement: %.2f dB\n', ...
    motionIncrease_dB(1) - motionIncrease_dB(2));
fprintf('Pre-walk near-DC suppression: %.2f dB\n', ...
    10*log10(dcBackground(2)/dcBackground(1)));
clear closeFile;

allValues = sort([displayValues{1}(:); displayValues{2}(:)]);
colorLimits = allValues(round([0.10 0.995]*(numel(allValues)-1)) + 1);
if colorLimits(2) <= colorLimits(1)
    colorLimits(2) = colorLimits(1) + 1;
end

figure('Color','w');
tiles = tiledlayout(1, 2, 'TileSpacing','compact');

for k = 1:2
    ax = nexttile;
    imagesc(ax, timeAxes{k}, frequencyAxes{k}, plotData{k});
    axis(ax, 'xy');
    clim(ax, colorLimits);
    xline(ax, 0, 'w--', 'Start walk');
    xline(ax, times(k,3)-times(k,2), 'w--', 'Stop walk');
    xlabel(ax, 'Time from walk start (s)');
    ylabel(ax, 'Frequency offset from pilot (Hz)');
    title(ax, labels{k});
end

colormap(turbo);
cb = colorbar;
cb.Layout.Tile = 'east';
cb.Label.String = 'PSD (dB re 1/Hz in capture units)';
title(tiles, 'Pluto+ walking test with and without static nulling');
%% Motion-band contrast over time (report Fig. 8)
figure('Color','w');
hold on;
for k = 1:2
    plot(timeAxes{k}, relativeMotion{k}, 'LineWidth', 1.2);
end
xline(0, ':', 'Walk start');
yline(0, ':');
xlabel('Time from walk start (s)');
ylabel('Power above pre-walk mean (dB)');
title('Motion-band power (7 to 25 Hz, both sides of DC)');
legend(labels, 'Location', 'best');
grid on;

%% Residual near-DC power over time (report Fig. 9)
figure('Color','w');
hold on;
for k = 1:2
    plot(timeAxes{k}, dcPower_dB{k}, 'LineWidth', 1.2);
end
xline(0, ':', 'Walk start');
xlabel('Time from walk start (s)');
ylabel('Power (dB re capture units squared)');
title('Residual near-DC power (|f| <= 2 Hz)');
legend(labels, 'Location', 'best');
grid on;
