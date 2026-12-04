 
from mqtt_connection import MQTT
from hrv_analysis import Analysis
from user_manager import Users
from machine import Pin
import json
class KubiosAnalysis(Analysis, MQTT):
    def __init__(self, oled):
        #inherit from Analysis and MQTT
        Analysis.__init__(self, oled)
        MQTT.__init__(self, oled)
        self._oled = oled
        self._kubios_response = None
        self._user = None
        #Error screen when the measurement fails
    def _measuring_error_screen(self):
        self._oled._fill(0)
        self._oled._draw_centered(["MEASURING ERROR", "PRESS TO RETURN"])
        self._oled._show()
        #Printing the results
    def _results_screen(self, mean_ppi, mean_hr, pns, sns, sdnn, rmssd, phys_age):
        self._oled._fill(0)
        self._oled._text("PPI: {} ms".format(mean_ppi), 0, 0, 1)
        self._oled._text("HR: {} bpm".format(mean_hr), 0, 9, 1)
        self._oled._text("PNS: {}".format(pns), 0, 18, 1)
        self._oled._text("SNS: {}".format(sns), 0, 27, 1)
        self._oled._text("SDNN: {} ms".format(sdnn), 0, 36, 1)
        self._oled._text("RMSSD: {} ms".format(rmssd), 0, 45, 1)
        self._oled._text("PHYS.AGE: {} Y".format(phys_age), 0, 54, 1)
        self._oled._show()
        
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
            data = parsed.get("data") #get the data from confirmation response
            if parsed["message"] == "OK" and data is not None:
                self._oled._show_text("RECEIVED ANSWER")
                return data
            else:
                self._oled._show_text("ERROR")
                pass
        except Exception as e:
            self._oled._show_text(lines=str(e))

    #checking if the patient is new
    def _patient_check(self, _kubios_response):
        try:
            self._user = Users() #Call user to fetch current user
            parsed = json.loads(_kubios_response)
            if parsed["message"] == "OK": #if message is OK
                data = parsed.get("data") #Get data
                if not data: #If data is empty
                    return False, None #Return False (Did not exist), and None
                #Compare current user to patients in data
                for patient in data:
                    if patient["Name"] == self._user.current_user:
                        return True, patient["ID"] #Return True (Exist) and their ID
                return False, None #Return False (Did not exist), and None
            else: #if message is not OK, counted as Failed
                return None, None
        except Exception as e:
            self._oled._show_text(lines=str(e))
            return None, None


    def _save_to_database(self, time_stamp, mean_hr, mean_ppi, rmssd, sdnn, sns, pns):
        # Registers the device, finds or creates the patient and uploads the record.
        # Every step returns None on failure, so we stop as soon as one fails.
        #When failed, promt for the user and wait for press
        response = self._register_device()
        if response is None or self._confirmation_from_kubios(response) is None:
            self._oled._show_text("REGISTER ERROR")
            self._wait_for_button_press()
            return

        response = self._list_patients()
        if response is None: #If response is None => Failed
            self._oled._show_text("LIST PATIENT ERROR")
            self._wait_for_button_press()
            return
        patient_exists, patient_id = self._patient_check(response)
        if patient_exists is None:
            self._oled._show_text("PATIENT CHECK FAILED")
            self._wait_for_button_press()
            return

        if not patient_exists: #If patient does not exist then add a new patient
            self._kubios_response = self._add_patient(self.user.current_user)  # Add the patient
            patient_id = self._confirmation_from_kubios(self._kubios_response)  # Take confirmation from kubios
            if patient_id is None:  # If no patient ID returned => request failed
                self._oled._show_text("ADD PATIENT FAILED")
                self._wait_for_button_press()
                return
        # Add patient records
        self._kubios_response = self._add_patient_record(
            time_stamp, mean_hr, mean_ppi, rmssd, sdnn, sns, pns, patient_id)
        if self._kubios_response is not None: #If respone not failed then notice the user
            self._added_to_database_screen()
            self._wait_for_button_press()
        else:
            self._oled._show_text("ADD RECORD FAILED")
            self._wait_for_button_press()

    def _wait_for_button_press(self):
        # Blocks until the user presses the button, then discards that press
        while not self._my_button.fifo.has_data():
            pass
        self._my_button.fifo.get()
 
    #main program
    def run(self):
        #setup button, connect to wifi them start screen
        self._setup_pins()
        wlan = self._connect_wlan()
        #If wlan failed then show user then wait for press to exit
        if wlan is None:
            self._oled._show_text("CONNECT FAILED")
            self._wait_for_button_press()
            return
        self._start_screen()
        self._hrv_data= self._get_data()
        if not self._hrv_data:
            return

        self._kubios_response = self._kubios_main(self._kubios_request_topic, self._hrv_data)
        #Assigns to variables
        mean_ppi, mean_hr, pns, sns, sdnn, rmssd, phys_age, time_stamp= self._filter_results(self._kubios_response)
        if mean_ppi == "?": #If mean_PPI returns ? => could not fetch the data
            self._measuring_error_screen()
            self._wait_for_button_press()
            return
        #Print on the screen
        self._results_screen(mean_ppi, mean_hr,pns, sns,sdnn, rmssd, phys_age)
        while True:
            self._wait_for_button_press()
            self._save_to_database(time_stamp, mean_hr, mean_ppi, rmssd, sdnn, sns, pns)
            break