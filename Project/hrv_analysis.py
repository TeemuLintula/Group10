import heart_rate_monitor
import calculation
from menu import print_hrv_results
from history_manager import History

#30 second analysis for Kubios and Basic HRV
class Analysis:

    def __init__(self, oled):
        self._oled = oled
        self._controls = None     #shared button and encoder from main.py, set in run
        self._hrv_data = []

    def _show_failure(self, error):
        #Prints error message on OLED if something goes wrong and prompts user to continue after pressing button
        self._oled._show_text(["FAILED", str(error)])
        self._controls.wait_for_button_press()

    #Starting measurement and getting data
    def _get_data(self):
        self._oled._show_text("PRESS TO START")
        self._controls.wait_for_button_press()
        self._controls.setup_pins()  #Reset the button press here
        try:
            return heart_rate_monitor.run(True, self._oled, self._controls)
        except Exception as error:
            self._show_failure(error)
            return None
        finally:
            self._controls.setup_pins()

    def run(self, controls):

        min_ppi_count = 10   #minimum amount of detected peaks to properly calcuate anything with PPI

        self._controls = controls
        self._controls.setup_pins()
        self._hrv_data = self._get_data()
        if self._hrv_data is None:
            return  #measurement cancelled or failed, back to the main menu
        if len(self._hrv_data) < min_ppi_count:
            #This will basically never happen but just in case it does we're prepared for it ;)
            self._oled._show_text(["NOT ENOUGH", "PEAKS DETECTED"])
            self._controls.wait_for_button_press()
            return

        self._oled._show_text("CALCULATING...")
        results = self._calculate_results(self._hrv_data)
        self._save_results(results)
        print_hrv_results(self._oled, results)
        self._controls.wait_for_button_press()

    #Calculating HRV values
    def _calculate_results(self, hrv_data):
        mean_ppi = calculation.calculate_mean_PPI(hrv_data)
        return {"Mean PPI": mean_ppi,
                "Mean HR": calculation.calculate_mean_HR(mean_ppi),
                "SDNN": calculation.calculate_SDNN(mean_ppi, hrv_data),
                "RMSSD": calculation.calculate_RMSSD(hrv_data)}

    def _save_results(self, results):
        self._oled._show_text("SAVING...")
        History().add_data(results)