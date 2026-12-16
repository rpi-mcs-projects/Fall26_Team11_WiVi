%% Plot the recorded calibration result (report Fig. 6).
% This CSV transcribes the supplied console result, not raw pilot measurements.
dataDir = fullfile(fileparts(mfilename('fullpath')), '..', 'data');
result = readtable(fullfile(dataDir, 'calibration_result.csv'));
figure('Color','w');
bar(result.verified_suppression_dB);
xticklabels({'Final null'});
ylabel('Coherent pilot suppression (dB)');
title('Measured calibration performance');
grid on;
fprintf('Verified suppression: %.2f dB\n', result.verified_suppression_dB);
fprintf('Relative weight: %.5f %+.5fj\n', result.p_real, result.p_imag);
