from led import Led
import hardware
import PPG_signal as PPG


class HeartRateMonitor:
    # Reads the PPG sensor, detects beats, drives the LED and draws the signal.
    # hrv_analysis True: measure PPIs for 35 s for the HRV analysis. False: show the live heart rate until cancelled.
    def __init__(self, hrv_analysis, oled, controls):
        self._hrv_analysis = hrv_analysis
        self._oled = oled
        self._controls = controls

        self._sample_rate_hz = hardware.HR_sensor.sample_rate_hz
        self._sample_period_s = 1 / self._sample_rate_hz
        self._measurement_s = 35        #length of the HRV measurement
        self._calibration_samples = round(5 / self._sample_period_s)          #first 5 s: calibrating, the signal is not shown and no PPIs are stored
        self._threshold_update_samples = round(2.5 / self._sample_period_s)   #recalculate the threshold every 2.5 s
        self._threshold_ratio = 0.2     #threshold is this far above the middle of the signal (fraction of its range)
        self._min_peak_gap = 75         #ignore peaks closer than 75 samples (0.3 s, about 200 BPM max)
        self._max_peak_gap = 500        #ignore gaps longer than 500 samples (2 s)
        self._ppi_window = 100          #keep only the most recent intervals
        self._led_on_samples = 25       #keep the LED on for 25 samples (100 ms at 250 Hz)
        self._heart_rate_average_count = 3   #heart rate shown is the average of this many beats
        self._ms_per_second = 1000
        self._seconds_per_minute = 60
        self._adc_pin = 26
        self._led_pin = 22              # external LED

        self._sensor = None
        self._indicator = None
        self._value = 0                 # latest sample
        self._previous_value = None     # last sample of the previous pass, used for drawing
        self._prev_sample = None        # previous sample, used for beat detection
        self._window = []               # recent samples, used for the threshold only
        self._threshold = None
        self._max_value = 0
        self._min_value = 0
        self._sample_index = 0          # position in the recording, counted from the start
        self._countdown = 0
        self._last_peak_index = None
        self._last_peak_time = None
        self._interval_times = []       # recent gaps between beats, in ms
        self._heart_rates = []          # heart rates of the latest beats, cleared after averaging
        self._heart_rate_avg = 0
        self._led_off_index = None      # sample index at which the LED should turn off
        self._graph_visible = False     # True once the PPG signal is allowed to be shown

    def _update_threshold(self):
        # Threshold is a bit above the middle of the signal range of the latest window
        highest = max(self._window)
        lowest = min(self._window)
        self._threshold = (highest + lowest) / 2 + (highest - lowest) * self._threshold_ratio
        self._max_value = highest
        self._min_value = lowest
        self._window.clear()

    def _register_beat(self, index):
        # Stores the gap to the previous beat and updates the heart rate
        peak_time = index * self._sample_period_s
        if self._last_peak_index is not None:
            gap_samples = index - self._last_peak_index
            gap_time = peak_time - self._last_peak_time

            # Only plausible gaps between two beats after the calibration are used as PPIs (in ms)
            if (self._min_peak_gap < gap_samples < self._max_peak_gap
                    and self._calibration_done(self._last_peak_index)):
                self._interval_times.append(int(gap_time * self._ms_per_second))

            # In case the measurement goes on for over 100 beats, drop the oldest
            if len(self._interval_times) > self._ppi_window:
                self._interval_times.pop(0)

            # The heart rate between two peaks, averaged over a few beats for a more accurate read
            self._heart_rates.append(self._seconds_per_minute / gap_time)
            if len(self._heart_rates) >= self._heart_rate_average_count:
                self._heart_rate_avg = sum(self._heart_rates) / len(self._heart_rates)
                self._heart_rates.clear()   # clear after averaging in order to save memory

        self._last_peak_index = index
        self._last_peak_time = peak_time

    def _detect_beat(self, sample):
        # A beat is a rising crossing of the threshold.
        # Crossings closer than min_peak_gap to the previous beat are ignored.
        if self._threshold is None or self._prev_sample is None:
            return
        if self._prev_sample < self._threshold and sample >= self._threshold:
            if self._last_peak_index is None or self._sample_index - self._last_peak_index >= self._min_peak_gap:
                self._indicator.on()
                self._led_off_index = self._sample_index + self._led_on_samples
                self._register_beat(self._sample_index)

    def _calibration_done(self, index):
        # The first beats are usually slightly off, so they are not used for the HRV analysis
        return index >= self._calibration_samples

    def _update_led(self):
        # Turn the LED off once its time is up
        if self._led_off_index is not None and self._sample_index >= self._led_off_index:
            self._indicator.off()
            self._led_off_index = None

    def _process_sample(self, sample):
        self._value = sample
        self._window.append(sample)
        if len(self._window) >= self._threshold_update_samples:
            self._update_threshold()
        self._detect_beat(sample)
        self._update_led()
        self._prev_sample = sample
        self._sample_index += 1
        self._countdown = int(self._measurement_s - self._sample_index / self._sample_rate_hz)

    def _update_display(self):
        # Beat detection and the LED work from the start; the signal is shown once the calibration is done
        if not self._graph_visible:
            if self._threshold is None or not self._calibration_done(self._sample_index):
                return
            self._oled._fill(0)
            self._oled._show()
            self._graph_visible = True
        shown = self._countdown if self._hrv_analysis else int(self._heart_rate_avg)
        PPG.run(self._value, self._previous_value, self._max_value, self._min_value,
                shown, self._hrv_analysis, self._oled)

    def _hrv_measurement_done(self):
        return (self._hrv_analysis and self._last_peak_time is not None
                and self._last_peak_time > self._measurement_s)

    def _stop(self):
        # Stops the sample timer and the LED, also when something went wrong
        if self._sensor is not None:
            self._sensor.stop_timer()
            while self._sensor.fifo.has_data():
                self._sensor.fifo.get()
        if self._indicator is not None:
            self._indicator.off()

    def run(self):
        # Returns the PPI list (ms) for an HRV measurement, or None if the user cancelled
        self._indicator = Led(self._led_pin)
        # Shared button and encoder from main.py: clear stale input before the sensor starts
        self._controls.setup_pins()
        self._sensor = hardware.HR_sensor(self._adc_pin)
        PPG.calibrating(self._oled)
        try:
            while True:
                if self._hrv_measurement_done():
                    return self._interval_times
                while self._sensor.fifo.has_data():
                    self._process_sample(self._sensor.fifo.get())
                self._update_display()
                #Button pressing cancels the measurement at any time
                if self._controls.button_handler.fifo.has_data():
                    self._controls.button_handler.fifo.get()
                    return None
                self._previous_value = self._value
        finally:
            self._stop()


def run(hrv_analysis, oled, controls):
    # Entry point used by main.py (normal heart rate) and hrv_analysis.py (HRV measurement)
    return HeartRateMonitor(hrv_analysis, oled, controls).run()