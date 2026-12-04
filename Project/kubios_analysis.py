 
from mqtt_connection import MQTT
from hrv_analysis import Analysis
from hardware import Button_handler, oled
from user_manager import Users
from machine import Pin
import time
import json
class KubiosAnalysis(Analysis, MQTT):
    def __init__(self):
        #inherit from Analysis
        Analysis.__init__(self)
        MQTT.__init__(self)
        self._kubios_response = None
        self._user = None
        #Error screen when the measurement fails
    def _measuring_error_screen(self):
        oled.fill(0)
        oled.text("MEASURING ERROR", 16, 24, 1)
        oled.text("PRESS TO RETURN", 32, 24, 1) #RECENTER THIS
        oled.show()
        #Printing the results
    def _results_screen(self, mean_ppi, mean_hr, pns, sns, sdnn, rmssd, phys_age):
        oled.fill(0)
        oled.text("PPI: {} ms".format(mean_ppi), 0, 0, 1)
        oled.text("HR: {} bpm".format(mean_hr), 0, 9, 1)
        oled.text("PNS: {}".format(pns), 0, 18, 1)
        oled.text("SNS: {}".format(sns), 0, 27, 1)
        oled.text("SDNN: {} ms".format(sdnn), 0, 36, 1)
        oled.text("RMSSD: {} ms".format(rmssd), 0, 45, 1)
        oled.text("PHYS.AGE: {} Y".format(phys_age), 0, 54, 1)
        oled.show()
        #Alerts the user, that the program is saving to the data base
    def _saving_to_db_screen(self):
        oled.fill(0)
        oled.text("SAVING TO DATABASE", 16, 24, 1)
        oled.show()
        
        #Filtering results from kubios
    def _filter_results(self,kubios_response):
        try:
            parsed = json.loads(self._kubios_response)
            data = parsed.get("data", {})
            analysis = data.get("analysis", {})
            mean_ppi = int(analysis.get("mean_rr_ms", "?"))
            mean_hr = int(analysis.get("mean_hr_bpm", "?"))
            pns = round(analysis.get("pns_index", "?"), 2)
            sns = round(analysis.get("sns_index", "?"),2)
            sdnn = int(analysis.get("sdnn_ms", "?"))
            rmssd = int(analysis.get("rmssd_ms", "?"))
            phys_age = int(analysis.get("physiological_age", "?"))
            time_stamp = analysis.get("create_timestamp", "?")
            time_stamp = int("".join(ch for ch in time_stamp if ch.isdigit()))
            return mean_ppi, mean_hr, pns, sns, sdnn, rmssd, phys_age, time_stamp
        except:
            return "?", "?", "?", "?","?", "?", "?", "?"
    #Confirmation that the device, patient, record is saved succesfully
    def _confirmation_from_kubios(self, kubios_response):
        try:
            parsed = json.loads(kubios_response)
            if parsed["message"] == "OK":
                self._show_text(oled, "OK")
                data = parsed.get("data") #Return data from confirmation, only used in add patient to fetch the patient id
                return data
            else:
                self._show_text(oled, "ERROR")
                pass
        except Exception as e:
            self._show_text(oled, lines=str(e))
    #checking if the patient is new
    def _patient_check(self, kubios_response):
        # Returns (exists, patient_id), or (None, None) if the response could not be read
        self._user = Users()
        try:
            parsed = json.loads(kubios_response)
            patients = parsed.get("data")
            if not patients:
                return False, 0
            for patient in patients:
                if patient["Name"] == self._user.current_user:
                    return True, patient["ID"]
            return False, 0
        except Exception as error:
            self._show_text(oled, str(error))
            return None, None

    def _save_to_database(self, time_stamp, mean_hr, mean_ppi, rmssd, sdnn, sns, pns):
        # Registers the device, finds or creates the patient and uploads the record.
        # Every step returns None on failure, so we stop as soon as one fails.
        response = self._register_device()
        if response is None:
            return
        self._confirmation_from_kubios(response)

        response = self._list_patients()
        if response is None:
            return
        patient_exists, patient_id = self._patient_check(response)
        if patient_exists is None:
            return

        if not patient_exists:
            response = self._add_patient(self._user.current_user)
            if response is None:
                return
            patient_id = self._confirmation_from_kubios(response)
            if patient_id is None:
                return

        self._kubios_response = self._add_patient_record(
            time_stamp, mean_hr, mean_ppi, rmssd, sdnn, sns, pns, patient_id)
        if self._kubios_response is not None:
            self._added_to_database_screen()

    def _wait_for_button_press(self):
        # Blocks until the user presses the button, then discards that press
        while not self._my_button.fifo.has_data():
            pass
        self._my_button.fifo.get()
 
    #main program
    def run(self):
        #Fetch kubios data
        self._start_screen()
        self._setup_pins()
        self._hrv_data= self._get_data()
        if not self._hrv_data:
            return
        self._connect_wlan(oled)
        self._kubios_response = self._kubios_main(self._KUBIOS_REQUEST_TOPIC, self._hrv_data)
        #Assigns to variables
        mean_ppi, mean_hr, pns, sns, sdnn, rmssd, phys_age, time_stamp= self._filter_results(self._kubios_response)
        if mean_ppi == "?":
            self._measuring_error_screen()
            self._wait_for_button_press()
            return
        #Print on the screen
        self._results_screen(mean_ppi, mean_hr,pns, sns,sdnn, rmssd, phys_age)
        while True:
            self._wait_for_button_press()
            self._save_to_database(time_stamp, mean_hr, mean_ppi, rmssd, sdnn, sns, pns)
            break