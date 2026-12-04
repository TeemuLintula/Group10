from machine import Pin, I2C, ADC
from fifo import Fifo
from led import Led
import time
from piotimer import Piotimer
import micropython
from ssd1306 import SSD1306_I2C
import hardware
import PPG_signal as PPG
#from machine import Pin, I2C
#from ssd1306 import SSD1306_I2C




def run(HRV_ANALYSIS, oled):
    SAMPLE_PERIOD_S = 0.004   # 250 Hz sampling: 1 sample every 4 ms
    DISPLAY_DELAY_S = 5       # calculations run from the start, but the PPG signal is shown only after this
    DISPLAY_DELAY_SAMPLES = round(DISPLAY_DELAY_S / SAMPLE_PERIOD_S)   # 1250 samples at 250 Hz
    THRESHOLD_UPDATE_S = 2.5  # recalculate the threshold every 2.5 s
    THRESHOLD_UPDATE_SAMPLES = round(THRESHOLD_UPDATE_S / SAMPLE_PERIOD_S)   # 625 samples at 250 Hz
    MIN_PEAK_GAP = 75         # ignore peaks closer than 75 samples (0.3 s, about 200 BPM max)
    MAX_PEAK_GAP = 500        # 7500 samples, meaning 30s
    PPI_WINDOW = 100          # keep only the most recent intervals
    LED_PIN = 22              # external LED
    LED_ON_SAMPLES = 25       # keep the LED on for 25 samples (100 ms at 250 Hz)
    HRV_ANALYSIS = HRV_ANALYSIS
    
    indicator = Led(LED_PIN)
    sensor = hardware.HR_sensor(26)
    #button setup
    button = Pin(12, mode = Pin.IN, pull = Pin.PULL_UP)
    my_button = hardware.Button_handler()
    button.irq(handler = my_button.handler, trigger = Pin.IRQ_FALLING, hard = True)
    
    value = 0
    window = []                 # recent samples, used for the threshold only
    threshold = None
    sample_index = 0            # position in the recording, counted from the start
    countdown = 0
    previous_value = None       # last value from the previous pass, used by PPG.run for drawing
    prev_sample = None          # previous sample, used for beat detection
    max_value = 0
    min_value = 0
    last_peak_index = None
    last_peak_time = None
    interval_samples = []       # recent gaps between beats, in samples
    interval_times = []         # recent gaps between beats, in seconds
    heart_rate = 0
    heart_rates = []            # one heart rate value per detected beat (after the first)
    heart_rate_avg = 0
    led_off_index = None        # sample index at which the LED should turn off
    updatePPG = False           # True once the PPG signal is allowed to be shown
    
    def calculate_threshold(values):
        max_value = max(values)
        min_value = min(values)
        return ((max_value + min_value) / 2) + (max_value - min_value) * 0.2, max_value, min_value
    
    def register_beat(index):
        # Stores the gap to the previous beat and updates the heart rate.
        nonlocal last_peak_index, last_peak_time, heart_rate, heart_rate_avg
        peak_time = index * SAMPLE_PERIOD_S
        if last_peak_index is not None:
            gap_samples = index - last_peak_index
            gap_time = peak_time - last_peak_time
            
            if gap_samples > MIN_PEAK_GAP and gap_samples < MAX_PEAK_GAP:
                interval_samples.append(gap_samples)
                interval_times.append(int(gap_time*1000)) #convert data in interval_time to ms

            #pop first item in interval times and interval samples in case the measurement goes on for over 100 beats or over around 1,5 minutes at ~60bpm
            if len(interval_times) > PPI_WINDOW:
                interval_times.pop(0)
                interval_samples.pop(0)

            #heart_rate contains the measured heart rate between two peaks
            #heart_rates contains 3 heart_rate samples and an average is calculated from these to get a more accurate read
            heart_rate = 60 / gap_time
            heart_rates.append(heart_rate)
            if len(heart_rates) >= 3:
                heart_rate_avg = sum(heart_rates) / len(heart_rates)
                heart_rates.clear()
                #clear after calculating average heart rate in order to save memory

        last_peak_index = index
        last_peak_time = peak_time
    
    PPG.calibrating(oled)

    while True:
        if last_peak_time is not None and last_peak_time > 35 and HRV_ANALYSIS == True:
            sensor.stop_timer()
            indicator.off()
            return interval_times
        while sensor.fifo.has_data():
            value = sensor.fifo.get()
            
            window.append(value)

            # Recalculate the threshold every THRESHOLD_UPDATE_SAMPLES samples
            if len(window) >= THRESHOLD_UPDATE_SAMPLES:
                threshold, max_value, min_value = calculate_threshold(window)
                window.clear()
                
            # A beat is a rising crossing of the threshold.
            # Crossings closer than MIN_PEAK_GAP to the previous beat are ignored.
            if threshold is not None and prev_sample is not None:
                if prev_sample < threshold and value >= threshold:
                    if last_peak_index is None or sample_index - last_peak_index >= MIN_PEAK_GAP:
                        indicator.on()
                        led_off_index = sample_index + LED_ON_SAMPLES
                        register_beat(sample_index)

            # Turn the LED off once its time is up
            if led_off_index is not None and sample_index >= led_off_index:
                indicator.off()
                led_off_index = None

            prev_sample = value
            sample_index += 1
            countdown = int(35 - sample_index / 250)
        
        # The calculations above run from the start; only the display waits for the delay
        if not updatePPG and threshold is not None and sample_index >= DISPLAY_DELAY_SAMPLES:
            if updatePPG == False:
                oled._fill(0)
                oled._show()
                updatePPG = True
            
        
        #Update the PPG signal
        if updatePPG and HRV_ANALYSIS == False:
            PPG.run(value, previous_value, max_value, min_value, int(heart_rate_avg), HRV_ANALYSIS, oled)
        elif updatePPG and HRV_ANALYSIS == True:
            PPG.run(value, previous_value, max_value, min_value, countdown, HRV_ANALYSIS, oled)
        
        #Button pressing logic: cancels the measurement at any time
        if my_button.fifo.has_data():
            my_button.fifo.get()
            sensor.stop_timer()
            indicator.off()
            while sensor.fifo.has_data():
                sensor.fifo.get()
            return None

            
        frequency = None
        if len(interval_times) > 0:
            mean_period = sum(interval_times) / len(interval_times)
            frequency = 1 / mean_period
        previous_value = value