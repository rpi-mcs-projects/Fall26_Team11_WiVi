#!/usr/bin/env python3
# -*- coding: utf-8 -*-

#
# SPDX-License-Identifier: GPL-3.0
#
# GNU Radio Python Flow Graph
# Title: wivi_nulling
# GNU Radio version: 3.10.12.0

from PyQt5 import Qt
from gnuradio import qtgui
from PyQt5.QtCore import QObject, pyqtSlot
from gnuradio import analog
from gnuradio import blocks
from gnuradio import eng_notation
from gnuradio import gr
from gnuradio.filter import firdes
from gnuradio.fft import window
import sys
import signal
from PyQt5 import Qt
from argparse import ArgumentParser
from gnuradio.eng_arg import eng_float, intx
from gnuradio import iio
import sip
import threading



class wivi_nulling(gr.top_block, Qt.QWidget):

    def __init__(self):
        gr.top_block.__init__(self, "wivi_nulling", catch_exceptions=True)
        Qt.QWidget.__init__(self)
        self.setWindowTitle("wivi_nulling")
        qtgui.util.check_set_qss()
        try:
            self.setWindowIcon(Qt.QIcon.fromTheme('gnuradio-grc'))
        except BaseException as exc:
            print(f"Qt GUI: Could not set Icon: {str(exc)}", file=sys.stderr)
        self.top_scroll_layout = Qt.QVBoxLayout()
        self.setLayout(self.top_scroll_layout)
        self.top_scroll = Qt.QScrollArea()
        self.top_scroll.setFrameStyle(Qt.QFrame.NoFrame)
        self.top_scroll_layout.addWidget(self.top_scroll)
        self.top_scroll.setWidgetResizable(True)
        self.top_widget = Qt.QWidget()
        self.top_scroll.setWidget(self.top_widget)
        self.top_layout = Qt.QVBoxLayout(self.top_widget)
        self.top_grid_layout = Qt.QGridLayout()
        self.top_layout.addLayout(self.top_grid_layout)

        self.settings = Qt.QSettings("gnuradio/flowgraphs", "wivi_nulling")

        try:
            geometry = self.settings.value("geometry")
            if geometry:
                self.restoreGeometry(geometry)
        except BaseException as exc:
            print(f"Qt GUI: Could not restore geometry: {str(exc)}", file=sys.stderr)
        self.flowgraph_started = threading.Event()

        ##################################################
        # Variables
        ##################################################
        self.tx_uri = tx_uri = 'usb:4.1.5'
        self.tx_att = tx_att = 30
        self.samp_rate = samp_rate = 1000000
        self.rx_uri = rx_uri = 'usb:4.1.5'
        self.rx_gain = rx_gain = 20
        self.rx_file = rx_file = 'rx_file.bin'
        self.rf_freq = rf_freq = 2450000000
        self.pilot_freq = pilot_freq = 100000
        self.p_real = p_real = 0.0
        self.p_imag = p_imag = 0.0
        self.manual_instructions = manual_instructions = 'Record at least 5s, then close this window.'
        self.capture_mode = capture_mode = 0

        ##################################################
        # Blocks
        ##################################################

        self._p_real_tool_bar = Qt.QToolBar(self)
        self._p_real_tool_bar.addWidget(Qt.QLabel("TX2 weight real" + ": "))
        self._p_real_line_edit = Qt.QLineEdit(str(self.p_real))
        self._p_real_tool_bar.addWidget(self._p_real_line_edit)
        self._p_real_line_edit.editingFinished.connect(
            lambda: self.set_p_real(eng_notation.str_to_num(str(self._p_real_line_edit.text()))))
        self.top_layout.addWidget(self._p_real_tool_bar)
        self._p_imag_tool_bar = Qt.QToolBar(self)
        self._p_imag_tool_bar.addWidget(Qt.QLabel("TX2 weight imag" + ": "))
        self._p_imag_line_edit = Qt.QLineEdit(str(self.p_imag))
        self._p_imag_tool_bar.addWidget(self._p_imag_line_edit)
        self._p_imag_line_edit.editingFinished.connect(
            lambda: self.set_p_imag(eng_notation.str_to_num(str(self._p_imag_line_edit.text()))))
        self.top_layout.addWidget(self._p_imag_tool_bar)
        # Create the options list
        self._capture_mode_options = [0, 1, 2, 3]
        # Create the labels list
        self._capture_mode_labels = ['Zero IQ', 'TX1 Only', 'TX2 Only', 'Nulled']
        # Create the combo box
        self._capture_mode_tool_bar = Qt.QToolBar(self)
        self._capture_mode_tool_bar.addWidget(Qt.QLabel("TX Mode" + ": "))
        self._capture_mode_combo_box = Qt.QComboBox()
        self._capture_mode_tool_bar.addWidget(self._capture_mode_combo_box)
        for _label in self._capture_mode_labels: self._capture_mode_combo_box.addItem(_label)
        self._capture_mode_callback = lambda i: Qt.QMetaObject.invokeMethod(self._capture_mode_combo_box, "setCurrentIndex", Qt.Q_ARG("int", self._capture_mode_options.index(i)))
        self._capture_mode_callback(self.capture_mode)
        self._capture_mode_combo_box.currentIndexChanged.connect(
            lambda i: self.set_capture_mode(self._capture_mode_options[i]))
        # Create the radio buttons
        self.top_layout.addWidget(self._capture_mode_tool_bar)
        self.qtgui_freq_sink_x_0 = qtgui.freq_sink_c(
            8192, #size
            window.WIN_BLACKMAN_hARRIS, #wintype
            0, #fc
            samp_rate, #bw
            "RX1 Spectrum", #name
            1,
            None # parent
        )
        self.qtgui_freq_sink_x_0.set_update_time(0.10)
        self.qtgui_freq_sink_x_0.set_y_axis((-140), 10)
        self.qtgui_freq_sink_x_0.set_y_label('Relative Gain', 'dB')
        self.qtgui_freq_sink_x_0.set_trigger_mode(qtgui.TRIG_MODE_FREE, 0.0, 0, "")
        self.qtgui_freq_sink_x_0.enable_autoscale(False)
        self.qtgui_freq_sink_x_0.enable_grid(False)
        self.qtgui_freq_sink_x_0.set_fft_average(1.0)
        self.qtgui_freq_sink_x_0.enable_axis_labels(True)
        self.qtgui_freq_sink_x_0.enable_control_panel(False)
        self.qtgui_freq_sink_x_0.set_fft_window_normalized(False)



        labels = ['', '', '', '', '',
            '', '', '', '', '']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ["blue", "red", "green", "black", "cyan",
            "magenta", "yellow", "dark red", "dark green", "dark blue"]
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]

        for i in range(1):
            if len(labels[i]) == 0:
                self.qtgui_freq_sink_x_0.set_line_label(i, "Data {0}".format(i))
            else:
                self.qtgui_freq_sink_x_0.set_line_label(i, labels[i])
            self.qtgui_freq_sink_x_0.set_line_width(i, widths[i])
            self.qtgui_freq_sink_x_0.set_line_color(i, colors[i])
            self.qtgui_freq_sink_x_0.set_line_alpha(i, alphas[i])

        self._qtgui_freq_sink_x_0_win = sip.wrapinstance(self.qtgui_freq_sink_x_0.qwidget(), Qt.QWidget)
        self.top_layout.addWidget(self._qtgui_freq_sink_x_0_win)
        self._manual_instructions_tool_bar = Qt.QToolBar(self)

        if None:
            self._manual_instructions_formatter = None
        else:
            self._manual_instructions_formatter = lambda x: str(x)

        self._manual_instructions_tool_bar.addWidget(Qt.QLabel("Capture"))
        self._manual_instructions_label = Qt.QLabel(str(self._manual_instructions_formatter(self.manual_instructions)))
        self._manual_instructions_tool_bar.addWidget(self._manual_instructions_label)
        self.top_grid_layout.addWidget(self._manual_instructions_tool_bar, 0, 0, 1, 1)
        for r in range(0, 1):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(0, 1):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.iio_fmcomms2_source_0 = iio.fmcomms2_source_fc32(rx_uri, [True, True, False, False], 32768)
        self.iio_fmcomms2_source_0.set_len_tag_key('')
        self.iio_fmcomms2_source_0.set_frequency(rf_freq)
        self.iio_fmcomms2_source_0.set_samplerate(samp_rate)
        if True:
            self.iio_fmcomms2_source_0.set_gain_mode(0, 'manual')
            self.iio_fmcomms2_source_0.set_gain(0, rx_gain)
        if False:
            self.iio_fmcomms2_source_0.set_gain_mode(1, 'manual')
            self.iio_fmcomms2_source_0.set_gain(1, rx_gain)
        self.iio_fmcomms2_source_0.set_quadrature(True)
        self.iio_fmcomms2_source_0.set_rfdc(True)
        self.iio_fmcomms2_source_0.set_bbdc(True)
        self.iio_fmcomms2_source_0.set_filter_params('Auto', '', 0, 0)
        self.iio_fmcomms2_sink_0 = iio.fmcomms2_sink_fc32(tx_uri, [True, True, True, True], 32768, False)
        self.iio_fmcomms2_sink_0.set_len_tag_key('')
        self.iio_fmcomms2_sink_0.set_bandwidth(1500000)
        self.iio_fmcomms2_sink_0.set_frequency(rf_freq)
        self.iio_fmcomms2_sink_0.set_samplerate(samp_rate)
        if True:
            self.iio_fmcomms2_sink_0.set_attenuation(0, tx_att)
        if True:
            self.iio_fmcomms2_sink_0.set_attenuation(1, tx_att)
        self.iio_fmcomms2_sink_0.set_filter_params('Auto', '', 0, 0)
        self.blocks_multiply_const_vxx_0_0 = blocks.multiply_const_cc(1.0 if capture_mode == 2 else (complex(p_real, p_imag) / (1.0 + p_real**2 + p_imag**2)**0.5 if capture_mode == 3 else 0.0))
        self.blocks_multiply_const_vxx_0 = blocks.multiply_const_cc(1.0 if capture_mode == 1 else (1.0 / (1.0 + p_real**2 + p_imag**2)**0.5 if capture_mode == 3 else 0.0))
        self.blocks_file_sink_0_0 = blocks.file_sink(gr.sizeof_gr_complex*1, rx_file, False)
        self.blocks_file_sink_0_0.set_unbuffered(False)
        self.analog_sig_source_x_0 = analog.sig_source_c(samp_rate, analog.GR_COS_WAVE, pilot_freq, 0.2, 0, 0)


        ##################################################
        # Connections
        ##################################################
        self.connect((self.analog_sig_source_x_0, 0), (self.blocks_multiply_const_vxx_0, 0))
        self.connect((self.analog_sig_source_x_0, 0), (self.blocks_multiply_const_vxx_0_0, 0))
        self.connect((self.blocks_multiply_const_vxx_0, 0), (self.iio_fmcomms2_sink_0, 0))
        self.connect((self.blocks_multiply_const_vxx_0_0, 0), (self.iio_fmcomms2_sink_0, 1))
        self.connect((self.iio_fmcomms2_source_0, 0), (self.blocks_file_sink_0_0, 0))
        self.connect((self.iio_fmcomms2_source_0, 0), (self.qtgui_freq_sink_x_0, 0))


    def closeEvent(self, event):
        self.settings = Qt.QSettings("gnuradio/flowgraphs", "wivi_nulling")
        self.settings.setValue("geometry", self.saveGeometry())
        self.stop()
        self.wait()

        event.accept()

    def get_tx_uri(self):
        return self.tx_uri

    def set_tx_uri(self, tx_uri):
        self.tx_uri = tx_uri

    def get_tx_att(self):
        return self.tx_att

    def set_tx_att(self, tx_att):
        self.tx_att = tx_att
        self.iio_fmcomms2_sink_0.set_attenuation(0, self.tx_att)
        self.iio_fmcomms2_sink_0.set_attenuation(1, self.tx_att)

    def get_samp_rate(self):
        return self.samp_rate

    def set_samp_rate(self, samp_rate):
        self.samp_rate = samp_rate
        self.analog_sig_source_x_0.set_sampling_freq(self.samp_rate)
        self.iio_fmcomms2_sink_0.set_samplerate(self.samp_rate)
        self.iio_fmcomms2_source_0.set_samplerate(self.samp_rate)
        self.qtgui_freq_sink_x_0.set_frequency_range(0, self.samp_rate)

    def get_rx_uri(self):
        return self.rx_uri

    def set_rx_uri(self, rx_uri):
        self.rx_uri = rx_uri

    def get_rx_gain(self):
        return self.rx_gain

    def set_rx_gain(self, rx_gain):
        self.rx_gain = rx_gain
        self.iio_fmcomms2_source_0.set_gain(0, self.rx_gain)
        self.iio_fmcomms2_source_0.set_gain(1, self.rx_gain)

    def get_rx_file(self):
        return self.rx_file

    def set_rx_file(self, rx_file):
        self.rx_file = rx_file
        self.blocks_file_sink_0_0.open(self.rx_file)

    def get_rf_freq(self):
        return self.rf_freq

    def set_rf_freq(self, rf_freq):
        self.rf_freq = rf_freq
        self.iio_fmcomms2_sink_0.set_frequency(self.rf_freq)
        self.iio_fmcomms2_source_0.set_frequency(self.rf_freq)

    def get_pilot_freq(self):
        return self.pilot_freq

    def set_pilot_freq(self, pilot_freq):
        self.pilot_freq = pilot_freq
        self.analog_sig_source_x_0.set_frequency(self.pilot_freq)

    def get_p_real(self):
        return self.p_real

    def set_p_real(self, p_real):
        self.p_real = p_real
        Qt.QMetaObject.invokeMethod(self._p_real_line_edit, "setText", Qt.Q_ARG("QString", eng_notation.num_to_str(self.p_real)))
        self.blocks_multiply_const_vxx_0.set_k(1.0 if self.capture_mode == 1 else (1.0 / (1.0 + self.p_real**2 + self.p_imag**2)**0.5 if self.capture_mode == 3 else 0.0))
        self.blocks_multiply_const_vxx_0_0.set_k(1.0 if self.capture_mode == 2 else (complex(self.p_real, self.p_imag) / (1.0 + self.p_real**2 + self.p_imag**2)**0.5 if self.capture_mode == 3 else 0.0))

    def get_p_imag(self):
        return self.p_imag

    def set_p_imag(self, p_imag):
        self.p_imag = p_imag
        Qt.QMetaObject.invokeMethod(self._p_imag_line_edit, "setText", Qt.Q_ARG("QString", eng_notation.num_to_str(self.p_imag)))
        self.blocks_multiply_const_vxx_0.set_k(1.0 if self.capture_mode == 1 else (1.0 / (1.0 + self.p_real**2 + self.p_imag**2)**0.5 if self.capture_mode == 3 else 0.0))
        self.blocks_multiply_const_vxx_0_0.set_k(1.0 if self.capture_mode == 2 else (complex(self.p_real, self.p_imag) / (1.0 + self.p_real**2 + self.p_imag**2)**0.5 if self.capture_mode == 3 else 0.0))

    def get_manual_instructions(self):
        return self.manual_instructions

    def set_manual_instructions(self, manual_instructions):
        self.manual_instructions = manual_instructions
        Qt.QMetaObject.invokeMethod(self._manual_instructions_label, "setText", Qt.Q_ARG("QString", str(self._manual_instructions_formatter(self.manual_instructions))))

    def get_capture_mode(self):
        return self.capture_mode

    def set_capture_mode(self, capture_mode):
        self.capture_mode = capture_mode
        self._capture_mode_callback(self.capture_mode)
        self.blocks_multiply_const_vxx_0.set_k(1.0 if self.capture_mode == 1 else (1.0 / (1.0 + self.p_real**2 + self.p_imag**2)**0.5 if self.capture_mode == 3 else 0.0))
        self.blocks_multiply_const_vxx_0_0.set_k(1.0 if self.capture_mode == 2 else (complex(self.p_real, self.p_imag) / (1.0 + self.p_real**2 + self.p_imag**2)**0.5 if self.capture_mode == 3 else 0.0))




def main(top_block_cls=wivi_nulling, options=None):

    qapp = Qt.QApplication(sys.argv)

    tb = top_block_cls()

    tb.start()
    tb.flowgraph_started.set()

    tb.show()

    def sig_handler(sig=None, frame=None):
        tb.stop()
        tb.wait()

        Qt.QApplication.quit()

    signal.signal(signal.SIGINT, sig_handler)
    signal.signal(signal.SIGTERM, sig_handler)

    timer = Qt.QTimer()
    timer.start(500)
    timer.timeout.connect(lambda: None)

    qapp.exec_()

if __name__ == '__main__':
    main()
