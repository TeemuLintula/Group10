from mqtt_connection import MQTT
from hrv_analysis import Analysis
from menu import print_lines
from user_manager import Users
import json

class KubiosAnalysis(Analysis, MQTT):
    def __init__(self, oled):
        #inherit from Analysis and MQTT
        Analysis.__init__(self, oled)
        MQTT.__init__(self, oled)
        self._kubios_response = None
        self._user = None

    def _show_error_and_wait(self, message):
        #Tells the user what failed and waits for a button press
        self._oled._show_text(message)
        self._controls.wait_for_button_press()

    #Error screen when the measurement fails
    def _measuring_error_screen(self):
        self._oled._draw_centered(["MEASURING ERROR", "PRESS TO RETURN"])

    #Printing the results
    def _results_screen(self, mean_ppi, mean_hr, pns, sns, sdnn, rmssd, phys_age):
        print_lines(self._oled, ["PPI: {} ms".format(mean_ppi),
                                 "HR: {} bpm".format(mean_hr),
                                 "PNS: {}".format(pns),
                                 "SNS: {}".format(sns),
                                 "SDNN: {} ms".format(sdnn),
                                 "RMSSD: {} ms".format(rmssd),
                                 "PHYS.AGE: {} Y".format(phys_age)])

    #Filtering results from kubios. Returns None if the response is missing or incomplete.
    def _filter_results(self, kubios_response):
        try:
            parsed = json.loads(kubios_response)
            analysis = parsed.get("data", {}).get("analysis", {})
            mean_ppi = int(analysis["mean_rr_ms"])
            mean_hr = int(analysis["mean_hr_bpm"])
            pns = round(analysis["pns_index"], 2)
            sns = round(analysis["sns_index"], 2)
            sdnn = int(analysis["sdnn_ms"])
            rmssd = int(analysis["rmssd_ms"])
            phys_age = int(analysis["physiological_age"])
            time_stamp = int("".join(ch for ch in analysis["create_timestamp"] if ch.isdigit()))
            return mean_ppi, mean_hr, pns, sns, sdnn, rmssd, phys_age, time_stamp
        except Exception:
            return None

    #Confirmation that the device, patient, record is saved succesfully. Returns the data of the answer or None.
    def _confirmation_from_kubios(self, kubios_response):
        try:
            parsed = json.loads(kubios_response)
            data = parsed.get("data") #get the data from confirmation response
            if parsed["message"] == "OK" and data is not None:
                self._oled._show_text("RECEIVED ANSWER")
                return data
            self._oled._show_text("ERROR")
            return None
        except Exception as error:
            self._oled._show_text(str(error))
            return None

    #checking if the patient is new. Returns (exists, id), or (None, None) if the answer could not be used
    def _patient_check(self, kubios_response):
        try:
            self._user = Users() #Call user to fetch current user
            parsed = json.loads(kubios_response)
            if parsed["message"] != "OK": #Anything else is counted as failed
                return None, None
            #Compare current user to the patients in data
            for patient in parsed.get("data") or []:
                if patient["Name"] == self._user.current_user:
                    return True, patient["ID"] #Exists, and their ID
            return False, None #Did not exist
        except Exception as error:
            self._oled._show_text(str(error))
            return None, None

    def _find_or_create_patient(self):
        #Returns the id of the current user as a patient, adding the patient if it is new.
        #Returns None after telling the user what failed.
        response = self._list_patients()
        if response is None:
            self._show_error_and_wait("LIST ERROR")
            return None
        patient_exists, patient_id = self._patient_check(response)
        if patient_exists is None:
            self._show_error_and_wait("CHECK FAILED")
            return None
        if patient_exists:
            return patient_id

        response = self._add_patient(self._user.current_user)
        patient_id = self._confirmation_from_kubios(response) if response is not None else None
        if patient_id is None: #No patient ID returned => request failed
            self._show_error_and_wait("PATIENT FAILED")
        return patient_id

    def _save_to_database(self, time_stamp, mean_hr, mean_ppi, rmssd, sdnn, sns, pns):
        #Registers the device, finds or creates the patient and uploads the record.
        #Every step returns None on failure, so we stop as soon as one fails.
        response = self._register_device()
        if response is None or self._confirmation_from_kubios(response) is None:
            self._show_error_and_wait("REGISTER ERROR")
            return
        patient_id = self._find_or_create_patient()
        if patient_id is None:
            return
        record_response = self._add_patient_record(
            time_stamp, mean_hr, mean_ppi, rmssd, sdnn, sns, pns, patient_id)
        if record_response is None:
            self._show_error_and_wait("RECORD FAILED")
            return
        self._added_to_database_screen()
        self._controls.wait_for_button_press()

    #main program
    def run(self, controls):
        self._controls = controls
        self._controls.setup_pins()
        #If wifi fails then tell the user and wait for a press to exit
        if self._connect_wlan() is None:
            self._show_error_and_wait("CONNECT FAILED")
            return
        self._hrv_data = self._get_data()
        if not self._hrv_data:
            return

        self._kubios_response = self._kubios_main(self._kubios_request_topic, self._hrv_data)
        results = self._filter_results(self._kubios_response)
        if results is None: #Could not fetch the data
            self._measuring_error_screen()
            self._controls.wait_for_button_press()
            return
        mean_ppi, mean_hr, pns, sns, sdnn, rmssd, phys_age, time_stamp = results
        self._results_screen(mean_ppi, mean_hr, pns, sns, sdnn, rmssd, phys_age)
        #A button press saves the results to the database
        self._controls.wait_for_button_press()
        self._save_to_database(time_stamp, mean_hr, mean_ppi, rmssd, sdnn, sns, pns)