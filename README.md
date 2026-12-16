# Human Motion Sensing Using Coherent RF Nulling

Keegan Cazalet and Alexander Neimeth

This project simulates and implements static RF nulling using two transmitters
and one receiver to observe human motion.

## Requirements

- MATLAB (R2022a or newer recommended) and Signal Processing Toolbox
- GNU Radio Companion 3.10.12.0 with IIO/FMComms blocks
- Python 3, NumPy, PyQt5 and Pluto+ IIO drivers
- Pluto+ SDR with two TX and one RX antenna (hardware experiments only)

## MATLAB Analysis

Download `rx_file.bin` from https://drive.google.com/file/d/1rjZLGKseI4S0kikFNPN8m1SebHar-rBu/view?usp=sharing and place it in
the `data/` folder. The walking timestamps and calibration log are included.

Open MATLAB in the repository root and run:

| Command | Report figures | Estimated runtime |
| --- | --- | --- |
| `run('simulation/signal_nulling_sim.m')` | Figs. 4–5 | Under 1 minute |
| `run('analysis/plot_calibration.m')` | Fig. 6 (logged calibration) | A few seconds |
| `run('analysis/walking_test.m')` | Figs. 7–9, Table II | 1–3 minutes |

Runtimes are approximate.

## Hardware Setup

1. Connect the Pluto+ SDR and antennas.
2. Open `hardware/wivi_nulling.grc` in GNU Radio Companion.
3. Set `tx_uri` and `rx_uri` to the connected SDR's URI and generate the Python flowgraph.
4. Run the following in the GNU Radio Python environment:

   ```sh
   cd hardware
   python wivi_auto_calibrate.py
   ```

5. Keep the room stationary and click **Calibrate static null**.
6. Record walking trials in Nulled and TX1 Only modes and note the timestamps.
   The capture is saved as `rx_file.bin`; rename it before starting another run.

## Credits

The nulling approach is based on Adib and Katabi, *See Through Walls with Wi-Fi!* (2013), adapted to a narrowband pilot. GNU Radio generates the Python flowgraph.
