import heart_rate_monitor
import calculation
from menu import Menu_Item
from history_manager import History
from hardware import Encoder, Button_handler
from machine import Pin
import time
 
# 30 second analysis for Kubios and Basic HRV
class Analysis:
    def __init__(self, oled):
        self._button = Pin(12, mode=Pin.IN, pull=Pin.PULL_UP)
        self._my_button = Button_handler()
        self._button.irq(handler=self._my_button.handler, trigger=Pin.IRQ_FALLING, hard=True)
        self._oled = oled
        self._hrv_data = []
        self._analysis_result = []
 
    # Start screen
    def _start_screen(self):
        # "PRESS TO START" is 13 chars = 104 px: x = (128 - 104) // 2 = 12, y = (64 - 8) // 2 = 28
        self._oled._fill(0)
        self._oled._text("PRESS TO START", 12, 28, 1)
        self._oled._show()
 
    # Getting the PPI data
    def _get_data(self):
        while True:
            self._start_screen()
            if self._my_button.fifo.has_data():
                self._my_button.fifo.get()
                self._setup_pins()  # wait for release and discard the extra click
                try:
                    result = heart_rate_monitor.run(True, self._oled)
                except Exception as e:
                    error_text = str(e)[:16]
                    self._oled._fill(0)
                    # "Failed" is 6 chars = 48 px: x = (128 - 48) // 2 = 40
                    self._oled._text("Failed", 40, 24, 1)
                    # Error text is centered on its own line
                    self._oled._text(error_text, (128 - len(error_text) * 8) // 2, 36, 1)
                    self._oled._show()
                    time.sleep(2)
                    result = None
                finally:
                    self._setup_pins()
                return result
 
    def _setup_pins(self):
        # wait until the button has been released and stable for 50 ms
        stable_since = time.ticks_ms()
        while time.ticks_diff(time.ticks_ms(), stable_since) < 50:
            if self._button.value() == 0:
                stable_since = time.ticks_ms()  # still pressed or bouncing, restart
 
        # re-attach the handler to the existing objects
        self._button.irq(handler=self._my_button.handler, trigger=Pin.IRQ_FALLING, hard=True)
 
        # drop anything queued while we were away
        while self._my_button.fifo.has_data():
            self._my_button.fifo.get()
        self._my_button.past_click = time.ticks_ms()
 
    # Main program
    def run(self):
        self._setup_pins()
        self._hrv_data = self._get_data()
        if not self._hrv_data:
            return  # back to the main menu
 
        # "CALCULATING..." is 14 chars = 112 px: x = (128 - 112) // 2 = 8, y = (64 - 8) // 2 = 28
        self._oled._fill(0)
        self._oled._text("CALCULATING...", 8, 28, 1)
        self._oled._show()
 
        self._results(self._hrv_data, self._my_button)
        self._print_hrv_result(self._analysis_result, self._my_button)
 
    # Calculating HRV values
    def _results(self, hrv_data, my_button):
        # Calculating the results
        mean_PPI = calculation.calculate_mean_PPI(hrv_data)
        mean_HR = calculation.calculate_mean_HR(mean_PPI)
        SDNN = calculation.calculate_SDNN(mean_PPI, hrv_data)
        RMSSD = calculation.calculate_RMSSD(hrv_data)
 
        # Put the result in the list
        self._analysis_result = [Menu_Item("Mean PPI:", mean_PPI),
                                Menu_Item("Mean HR:", mean_HR),
                                Menu_Item("SDNN:", SDNN),
                                Menu_Item("RMSSD:", RMSSD)]
        results = {"Mean PPI": mean_PPI,
                   "Mean HR": mean_HR,
                   "SDNN": SDNN,
                   "RMSSD": RMSSD
                   }
 
        # "SAVING..." is 9 chars = 72 px: x = (128 - 72) // 2 = 28, y = 28
        self._oled._fill(0)
        self._oled._text("SAVING...", 28, 28, 1)
        self._oled._show()
 
        # Save data
        history = History()
        history.add_data(results)
 
    # Print the HRV result
    def _print_hrv_result(self, analysis_result, my_button):
        self._oled._fill(0)
        for i, item in enumerate(self._analysis_result):
            self._oled._text(f"{item.text} {int(item.program)}", 0, i + i * 8 + 4, 1)
        self._oled._show()
 
        # Wait for button press to continue
        while True:
            if self._my_button.fifo.has_data():
                self._my_button.fifo.get()
                break
 