"""Add one-click static null calibration to a generated GNU Radio QT graph.

Generate wivi_nulling.py from GRC, then run this file next to it using the
same Python environment as GNU Radio Companion. The original GRC graph
must have capture_mode, p_real, p_imag and the two normalized TX weights.
"""
import argparse
import importlib.util
import math
from pathlib import Path
import signal
import sys
from threading import Lock


def ratio_db(a, b):
    return 10 * math.log10(max(a, sys.float_info.min) /
                           max(b, sys.float_info.min))


def calibration(passes=3, floor_margin_db=3.0):
    """Yield mode, weight, and description. Receive measured pilot power."""
    floor = yield 0, None, "Measuring Zero IQ"
    tx1 = yield 1, None, "Measuring TX1-only reference"
    tx2 = yield 2, None, "Measuring TX2-only reference"
    if min(tx1, tx2) <= 10 * floor or min(tx1, tx2) <= 0:
        raise ValueError("Both solo pilots must be clear and at least 10 dB above Zero IQ.")

    tx2_power = tx2 - floor
    weight = 0j
    best = tx1
    for attempt in range(passes):
        if attempt and ratio_db(best, floor) <= floor_margin_db:
            break

        # Center the first four probes at zero. Subsequent probes bracket
        # the best weight found so far. Undo TX power normalization before
        # differencing opposite probes to recover the quadratic's gradient.
        excess = max(best - floor, 0) * (1 + abs(weight)**2)
        distance = max(0.005, 0.5 * math.sqrt(excess / tx2_power))
        probe_weights = [weight + distance * axis for axis in (1, -1, 1j, -1j)]
        probe_powers = []
        for index, probe in enumerate(probe_weights, start=1):
            power = yield 3, probe, f"Pass {attempt + 1}: measuring probe {index}/4"
            probe_powers.append(power)

        energies = [(power - floor) * (1 + abs(probe)**2)
                    for power, probe in zip(probe_powers, probe_weights)]
        correction = complex(energies[1] - energies[0], energies[3] - energies[2])
        candidate = weight + correction / (4 * distance * tx2_power)
        candidate_power = yield 3, candidate, f"Pass {attempt + 1}: testing predicted null"

        options = [(best, weight), (candidate_power, candidate)]
        options.extend(zip(probe_powers, probe_weights))
        next_power, next_weight = min(options, key=lambda result: result[0])
        if ratio_db(best, next_power) < 0.25:
            break
        best, weight = next_power, next_weight

    reference = yield 1, None, "Verifying TX1-only reference"
    final = yield 3, weight, "Verifying final null"
    return {"weight": weight, "suppression": ratio_db(reference, final),
            "above_floor": ratio_db(final, floor),
            "reference_change": ratio_db(reference, tx1),
            "repeat_change": ratio_db(final, best)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graph", type=Path, default=Path(__file__).with_name("wivi_nulling.py"))
    parser.add_argument("--rx-block", default="iio_fmcomms2_source_0",
                        help="ID of the FMComms receive source in GRC (default: iio_fmcomms2_source_0)")
    parser.add_argument("--settle", type=float, default=0.5,
                        help="seconds to discard after each change (default: 0.5)")
    parser.add_argument("--passes", type=int, default=3)
    args = parser.parse_args()
    if not math.isfinite(args.settle) or args.settle < 0 or args.passes < 1:
        parser.error("--settle must be nonnegative and --passes must be at least 1")

    try:
        import numpy as np
        from gnuradio import gr
        from PyQt5 import QtCore, QtWidgets
    except ImportError as exc:
        parser.exit(1, f"Start this script in your GNU Radio Python environment: {exc}\n")

    graph_path = args.graph.resolve()
    if not graph_path.is_file():
        parser.error(f"Generate the flowgraph in GRC first. File missing: {graph_path}")
    sys.path.insert(0, str(graph_path.parent))
    spec = importlib.util.spec_from_file_location(graph_path.stem, graph_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    graph_class = getattr(module, graph_path.stem, None)
    if graph_class is None:
        parser.error("Use the generated Python filename that matches your GRC Options ID.")

    app = QtWidgets.QApplication(sys.argv[:1])
    graph = graph_class()
    setters = ("set_capture_mode", "set_p_real", "set_p_imag")
    if not all(callable(getattr(graph, name, None)) for name in setters):
        parser.error("The graph needs QT variables capture_mode, p_real, and p_imag.")
    rx_source = getattr(graph, args.rx_block, None)
    if rx_source is None:
        parser.error(f'RX block "{args.rx_block}" not found. Use its GRC ID with --rx-block.')
    layout = getattr(graph, "top_layout", None) or graph.layout()
    if layout is None:
        parser.error("Generate the graph with QT GUI enabled.")

    sample_rate = float(getattr(graph, "samp_rate", 1e6))
    pilot_frequency = float(getattr(graph, "pilot_freq", 100e3))
    block_size = round(sample_rate * 0.05)

    class PilotTap(gr.sync_block):
        """Capture five fresh 50 ms windows from the live complex stream."""

        def __init__(self):
            super().__init__(name="Auto calibration pilot tap",
                             in_sig=[np.complex64], out_sig=[])
            self.window = np.exp(
                -2j * np.pi * pilot_frequency / sample_rate * np.arange(block_size)
            ).astype(np.complex64)
            self.data = np.empty((5, block_size), dtype=np.complex64)
            self.pending = None
            self.result = None
            self.lock = Lock()

        def arm(self, skip):
            with self.lock:
                self.result = None
                self.pending = (skip, 0)

        def cancel(self):
            with self.lock:
                self.pending = None
                self.result = None

        def work(self, input_items, output_items):
            samples = input_items[0]
            with self.lock:
                self.capture(samples)
            return len(samples)

        def capture(self, samples):
            request = self.pending
            if request is not None:
                skip, filled = request
                start = min(skip, len(samples))
                skip -= start
                count = min(len(samples) - start, self.data.size - filled)
                self.data.flat[filled:filled + count] = samples[start:start + count]
                filled += count
                if filled == self.data.size:
                    self.pending = None
                    # Power averaging works even when absolute phase differs
                    # across windows. The window is an unweighted tone match.
                    estimates = self.data @ self.window / block_size
                    self.result = float(np.mean(np.abs(estimates)**2))
                else:
                    self.pending = (skip, filled)

    tap = PilotTap()
    graph.connect((rx_source, 0), (tap, 0))

    button = QtWidgets.QPushButton("Calibrate static null")
    status = QtWidgets.QLabel("Keep the room still, then click Calibrate.")
    status.setWordWrap(True)
    layout.addWidget(button)
    layout.addWidget(status)

    timer = QtCore.QTimer()
    timer.setInterval(40)
    run = None
    clock = QtCore.QElapsedTimer()
    previous = None

    def apply_mode(mode, weight):
        if weight is not None:
            graph.set_p_real(weight.real)
            graph.set_p_imag(weight.imag)
        graph.set_capture_mode(mode)

    def collect(command):
        mode, weight, description = command
        status.setText(description)
        apply_mode(mode, weight)
        tap.arm(round(args.settle * sample_rate))
        clock.restart()

    def finish(message):
        nonlocal run
        timer.stop()
        tap.cancel()
        run = None
        status.setText(message)
        print(message, flush=True)
        button.setEnabled(True)

    def tick():
        if tap.result is None:
            if clock.elapsed() > (args.settle + 5) * 1000:
                mode, weight = previous
                apply_mode(mode, weight)
                finish("Calibration timed out waiting for fresh RX samples. Check the radio stream.")
            return
        try:
            collect(run.send(tap.result))
        except StopIteration as completed:
            result = completed.value
            weight = result["weight"]
            message = (f'Suppression {result["suppression"]:.2f} dB | '
                       f'{result["above_floor"]:+.2f} dB vs Zero IQ | '
                       f'p = {weight.real:.8f}{weight.imag:+.8f}j\n'
                       f'TX1 reference change {result["reference_change"]:+.2f} dB | '
                       f'Final null vs best probe {result["repeat_change"]:+.2f} dB. '
                       'Weight held in Nulled mode.')
            finish(message)
        except (ValueError, ArithmeticError) as exc:
            mode, weight = previous
            apply_mode(mode, weight)
            finish(f"Calibration stopped. {exc}")

    def start():
        nonlocal run, previous
        previous = (graph.capture_mode, complex(graph.p_real, graph.p_imag))
        button.setEnabled(False)
        run = calibration(args.passes)
        collect(next(run))
        timer.start()

    timer.timeout.connect(tick)
    button.clicked.connect(start)
    signal.signal(signal.SIGINT, lambda *_: graph.close())
    heartbeat = QtCore.QTimer()
    heartbeat.timeout.connect(lambda: None)
    heartbeat.start(250)
    graph.start()
    graph.show()
    try:
        return app.exec_()
    finally:
        timer.stop()
        graph.stop()
        graph.wait()


if __name__ == "__main__":
    raise SystemExit(main())
