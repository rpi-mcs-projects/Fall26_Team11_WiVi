%% Device-free motion sensing with narrowband static nulling
% Two coherent transmitters, one receiver, and a constant baseband pilot.
% The model tests static suppression and detection of a simulated motion
% interval. Time is sampled at the Doppler processing rate; the two moving
% paths are prescribed channel responses. The model does not estimate
% position or simulate Wi-Fi OFDM, receiver clipping, or channel drift.

clear;
clc;
close all;
rng(1, 'twister');

%% Experiment settings
sampleRate = 1000;                   % Complex baseband samples/s
duration = 10;                       % seconds
time = (0:sampleRate*duration-1).' / sampleRate;
sampleCount = numel(time);
pilotCount = 10000;                  % Samples in each solo calibration
staticChannels = [0.80 + 0.50i, -0.58 + 0.61i];
referenceSNR_dB = 40;                % TX1 reference, with unit TX power
noisePower = abs(staticChannels(1))^2 / 10^(referenceSNR_dB/10);

motionStart = 2;                     % seconds
motionStop = 8;
rampDuration = 0.25;
movingAmplitudes = [0.010, 0.008];
movingDopplerHz = [15, 12];
movingPhaseRad = [0, pi/3];

windowLength = sampleRate;           % 1 s gives 1 Hz FFT bins
hopLength = sampleRate / 5;          % 0.2 s between frames
dopplerBandHz = [5, 25];             % Apply to both positive and negative Hz
referenceFalseAlarm = 0.05;          % Threshold from independent quiet data
thresholdRecordSeconds = 60;
trialCount = 200;

%% Calibrate the two stationary channels and apply equal-power weights
% Each TX sends a unit-amplitude pilot while the other is silent.
% For x[n] = 1, averaging the received samples estimates the channel.
channelEstimates = estimateChannels(staticChannels, pilotCount, noisePower);

% [h2; -h1] is orthogonal in the weighted sum h1*w1 + h2*w2.
% Its direction is equivalent to [1; -h1/h2] without dividing by h2.
% Unit norm holds total TX power equal to the TX1-only reference.
nulledWeights = nullWeights(channelEstimates);
tx1Weights = [1; 0];
staticReference = staticChannels * tx1Weights;
staticResidual = staticChannels * nulledWeights;
assert(abs(channelEstimates * nulledWeights) < 1e-12, ...
    'The weights must cancel the estimated static channels.');
assert(abs(sum(abs(nulledWeights).^2) - 1) < 1e-12, ...
    'The nulling weights must preserve total transmit power.');

%% Capture static controls and simulate a walk
% A tapered motion envelope reduces artificial wideband transients at
% start and stop. Each moving path has its own amplitude, phase and Doppler.
rampIn = min(max((time - motionStart)/rampDuration, 0), 1);
rampOut = min(max((motionStop - time)/rampDuration, 0), 1);
motionEnvelope = 0.5 - 0.5*cos(pi * min(rampIn, rampOut));
movingPaths = motionEnvelope .* movingAmplitudes .* ...
    exp(1i*(2*pi*time*movingDopplerHz + movingPhaseRad));

% Reuse the same receiver noise across the four conditions to isolate the
% change due to the weights and motion. Calibration, threshold estimation
% and repeated static trials use independent noise.
receiverNoise = complexNoise(sampleCount, 1, noisePower);
emptyTx1 = staticReference + receiverNoise;
emptyNulled = staticResidual + receiverNoise;
walkTx1 = emptyTx1 + movingPaths * tx1Weights;
walkNulled = emptyNulled + movingPaths * nulledWeights;
rxOff = complexNoise(sampleCount, 1, noisePower);
captures = [emptyTx1, emptyNulled, walkTx1, walkNulled];
conditionLabels = {'Empty room, TX1 only', 'Empty room, nulled', ...
    'Motion, TX1 only', 'Motion, nulled'};
conditionColors = [0.66 0.31 0.13; 0.12 0.43 0.66];

%% Quantify static suppression
powerTx1 = mean(abs(emptyTx1).^2);
powerNulled = mean(abs(emptyNulled).^2);
powerRxOff = mean(abs(rxOff).^2);
totalSuppression_dB = 10*log10(powerTx1 / powerNulled);
staticOnlySuppression_dB = 10*log10( ...
    abs(staticReference)^2 / max(abs(staticResidual)^2, realmin));

% Measure independent static trials with randomized complex channels.
% Every trial uses the same receiver noise floor and matched TX power.
trialSuppression_dB = zeros(trialCount, 1);
for trial = 1:trialCount
    channels = complexNoise(1, 2, 1);
    estimates = estimateChannels(channels, pilotCount, noisePower);
    weights = nullWeights(estimates);
    tx1Capture = channels(1) + complexNoise(sampleCount, 1, noisePower);
    nullCapture = channels*weights + complexNoise(sampleCount, 1, noisePower);
    trialSuppression_dB(trial) = 10*log10( ...
        mean(abs(tx1Capture).^2) / mean(abs(nullCapture).^2));
end

%% Measure Doppler and detect the motion interval
% Use a two-sided PSD in power/Hz. The detector integrates PSD from 5 to
% 25 Hz on both sides of DC and uses an independent static control for
% its threshold. The same threshold applies to all four test conditions.
[psd, frequencyHz, frameTime] = dopplerPSD(captures, ...
    sampleRate, windowLength, hopLength);
dopplerBins = abs(frequencyHz) >= dopplerBandHz(1) & ...
    abs(frequencyHz) <= dopplerBandHz(2);
binWidth = sampleRate / windowLength;
dopplerPower = reshape(sum(psd(dopplerBins,:,:), 1), [], size(captures, 2)) ...
    * binWidth;

quietCalibration = staticResidual + ...
    complexNoise(thresholdRecordSeconds*sampleRate, 1, noisePower);
quietPSD = dopplerPSD(quietCalibration, sampleRate, windowLength, hopLength);
quietBandPower = sort(sum(quietPSD(dopplerBins,:), 1) * binWidth);
thresholdIndex = ceil((1 - referenceFalseAlarm) * numel(quietBandPower));
thresholdPower = quietBandPower(thresholdIndex);
detected = dopplerPower > thresholdPower;

% Score whole windows inside or outside the motion interval. Exclude the
% transition windows because they contain both static and moving samples.
halfWindow = (windowLength - 1)/(2*sampleRate);
fullyMoving = frameTime - halfWindow >= motionStart + rampDuration & ...
    frameTime + halfWindow <= motionStop - rampDuration;
fullyStill = frameTime + halfWindow <= motionStart | ...
    frameTime - halfWindow >= motionStop;

motionSNR_dB = 10*log10(mean(abs(movingPaths(motionEnvelope == 1,:) * ...
    [tx1Weights, nulledWeights]).^2, 1) / noisePower);
meanMotionPSD = mean(psd(dopplerBins, fullyMoving, 3:4), 2);
bandFrequencies = frequencyHz(dopplerBins);
[~, strongestBin] = max(meanMotionPSD, [], 1);
peakDopplerHz = bandFrequencies(strongestBin(:));

%% Report results
fprintf('\nDEVICE-FREE MOTION SENSING | NARROWBAND SIMULATION\n');
fprintf('Estimated TX1 channel: %+.6f %+.6fi\n', ...
    real(channelEstimates(1)), imag(channelEstimates(1)));
fprintf('Estimated TX2 channel: %+.6f %+.6fi\n', ...
    real(channelEstimates(2)), imag(channelEstimates(2)));
fprintf('TX weights at unit total power: [%+.6f %+.6fi; %+.6f %+.6fi]\n', ...
    real(nulledWeights(1)), imag(nulledWeights(1)), ...
    real(nulledWeights(2)), imag(nulledWeights(2)));
fprintf('\nStatic received power, TX1 only: %.6g\n', powerTx1);
fprintf('Static received power, nulled: %.6g\n', powerNulled);
fprintf('Receiver-only power: %.6g\n', powerRxOff);
fprintf('Total received-power reduction: %.2f dB\n', totalSuppression_dB);
fprintf('Static-component reduction, using true channels: %.2f dB\n', ...
    staticOnlySuppression_dB);
fprintf('Median total reduction across %d static trials: %.2f dB\n', ...
    trialCount, median(trialSuppression_dB));
fprintf('\nMotion-component broadband SNR, TX1/nulled: %.2f / %.2f dB\n', ...
    motionSNR_dB(1), motionSNR_dB(2));
fprintf('Strongest motion-band frequency, TX1/nulled: %+.1f / %+.1f Hz\n', ...
    peakDopplerHz(1), peakDopplerHz(2));
fprintf('Motion-band threshold: %.3g (quiet calibration, %.0f%% target exceedance)\n', ...
    thresholdPower, 100*referenceFalseAlarm);
fprintf('Empty-room false alarms, TX1/nulled: %.1f%% / %.1f%%\n', ...
    100*mean(detected(:,1)), 100*mean(detected(:,2)));
fprintf('Motion detection during walk, TX1/nulled: %.1f%% / %.1f%%\n', ...
    100*mean(detected(fullyMoving,3)), 100*mean(detected(fullyMoving,4)));
fprintf('False alarms outside walk, TX1/nulled: %.1f%% / %.1f%%\n', ...
    100*mean(detected(fullyStill,3)), 100*mean(detected(fullyStill,4)));

%% Plot static nulling results
figure('Name', 'Static nulling', 'Color', 'w');
tiledlayout(1, 2, 'TileSpacing', 'compact');
nexttile;
bar(10*log10([powerTx1, powerNulled, powerRxOff]));
xticklabels({'TX1 only', 'Nulled', 'TX off'});
ylabel('Total received power (dB re 1)');
title(sprintf('Static suppression: %.1f dB', totalSuppression_dB));
grid on;

nexttile;

histogram(trialSuppression_dB, 'BinWidth', 5, ...
    'FaceColor', [0.12 0.43 0.66], 'EdgeColor', 'w');
hold on;

medianSuppression_dB = median(trialSuppression_dB);
xline(medianSuppression_dB, 'k--', ...
    sprintf('Median: %.2f dB', medianSuppression_dB), ...
    'LineWidth', 1.5, 'LabelVerticalAlignment', 'top');

xlabel('Power reduction (dB)');
ylabel('Number of runs');
title(sprintf('Static cancellation across %d simulated runs', trialCount));
grid on;
hold off;

%% Compare the four conditions on a shared dB scale
figure('Name', 'Doppler comparison', 'Color', 'w');
tiles = tiledlayout(2, 2, 'TileSpacing', 'compact');
displayBins = abs(frequencyHz) <= 40;
% One absolute scale for all panels. Cap the DC display so that the
% Doppler returns and noise remain visible in the TX1-only panels.
noisePSD = noisePower / sampleRate;
displayLimits = 10*log10(noisePSD) + [-12, 32];
colormap(parula);
for condition = 1:size(captures, 2)
    ax = nexttile;
    panel_dB = 10*log10(max(psd(displayBins,:,condition), realmin));
    imagesc(ax, frameTime, frequencyHz(displayBins), panel_dB, displayLimits);
    axis(ax, 'xy');
    xlim(ax, [0, duration]);
    xlabel(ax, 'Time (s)');
    ylabel(ax, 'Frequency (Hz)');
    title(ax, conditionLabels{condition});
    if condition >= 3
        xline(ax, motionStart, 'w--');
        xline(ax, motionStop, 'w--');
    end
end
scale = colorbar;
scale.Layout.Tile = 'east';
scale.Label.String = 'PSD (dB re 1/Hz)';
title(tiles, 'Received Doppler power with and without static nulling');

%% Compare spectra over frames entirely within the walk
figure('Name', 'Motion spectrum', 'Color', 'w');
walkPSD = reshape(mean(psd(:, fullyMoving, 3:4), 2), windowLength, 2);
ax = axes;
hold(ax, 'on');
spectrumLines = gobjects(1, 2);
for source = 1:2
    spectrumLines(source) = plot(ax, frequencyHz, ...
        10*log10(max(walkPSD(:,source), realmin)), ...
        'Color', conditionColors(source,:), 'LineWidth', 1.4);
end
xline(ax, 0, ':', 'Static / DC');
xlim(ax, [-40 40]);
xlabel(ax, 'Frequency (Hz)');
ylabel(ax, 'Mean PSD (dB re 1/Hz)');
title(ax, 'Received spectrum during the simulated walk');
legend(ax, spectrumLines, conditionLabels(3:4), 'Location', 'northeast');
grid(ax, 'on');

%% Show motion-band power against the calibrated threshold
figure('Name', 'Motion detection', 'Color', 'w');
tiles = tiledlayout(2, 1, 'TileSpacing', 'compact');
for source = 1:2
    ax = nexttile;
    noiseTrace = plot(ax, frameTime, 10*log10(dopplerPower(:,source)), ...
        'Color', [0.55 0.56 0.59], 'LineWidth', 1);
    hold(ax, 'on');
    walkTrace = plot(ax, frameTime, 10*log10(dopplerPower(:,source+2)), ...
        'Color', conditionColors(source,:), 'LineWidth', 1.6);
    limitTrace = yline(ax, 10*log10(thresholdPower), 'k--');
    xline(ax, motionStart, ':');
    xline(ax, motionStop, ':');
    xlim(ax, [0 duration]);
    ylabel(ax, 'Band power (dB re 1)');
    title(ax, conditionLabels{source+2});
    legend(ax, [noiseTrace, walkTrace, limitTrace], ...
        {'Empty control', 'Walk trial', 'Detection threshold'}, ...
        'Location', 'northwest');
    grid(ax, 'on');
end
xlabel(tiles, 'Time (s)');
title(tiles, 'Energy in the 5 to 25 Hz Doppler band, both sides of DC');

%% Local functions
function estimates = estimateChannels(channels, pilotCount, noisePower)
    soloReceptions = channels + complexNoise(pilotCount, numel(channels), noisePower);
    estimates = mean(soloReceptions, 1);
end

function weights = nullWeights(estimates)
    weights = [estimates(2); -estimates(1)] / norm(estimates);
end

function samples = complexNoise(rowCount, columnCount, noisePower)
    samples = sqrt(noisePower/2) * ...
        (randn(rowCount, columnCount) + 1i*randn(rowCount, columnCount));
end

function [psd, frequencyHz, frameTime] = dopplerPSD(samples, sampleRate, windowLength, hopLength)
    frameStarts = 1:hopLength:size(samples, 1)-windowLength+1;
    offsets = (0:windowLength-1).';
    frameIndices = offsets + frameStarts;
    window = 0.5 - 0.5*cos(2*pi*offsets/windowLength);    % Periodic Hann
    psd = zeros(windowLength, numel(frameStarts), size(samples, 2));
    for condition = 1:size(samples, 2)
        column = samples(:,condition);
        frames = window .* column(frameIndices);
        spectrum = fftshift(fft(frames, [], 1), 1);
        psd(:,:,condition) = abs(spectrum).^2 / (sampleRate*sum(window.^2));
    end
    frequencyHz = (-floor(windowLength/2):ceil(windowLength/2)-1).' * ...
        (sampleRate/windowLength);
    frameTime = ((frameStarts.' - 1) + (windowLength-1)/2) / sampleRate;
end
