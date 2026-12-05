import json
import network
from time import sleep, ticks_ms, ticks_diff
from umqtt.simple import MQTTClient
from config import SSID, PASSWORD, BROKER_IP, BROKER_PORT, DEVICE_NAME


class MQTT:
    def __init__(self, oled):
        self._kubios_response_topic = b"kubios/response"
        self._kubios_request_topic = b"kubios/request"
        self._add_device_topic = b"database/devices/add"
        self._add_patient_topic = b"database/patients/add"
        self._list_patient_topic = b"database/patients/list"
        self._add_patient_record_topic = b"database/records/add"
        self._database_response_topic = b"database/response"
        self._kubios_timeout_s = 10       # waiting for the analysis
        self._database_timeout_s = 5      # waiting for the database answers
        self._wifi_timeout_s = 10
        self._ms_per_second = 1000
        self._oled = oled
        # Updated by the MQTT callback and read while waiting for an answer
        self._state = {
            "message": None,
            "received": False,
        }


    #All screens that can be called are listed here nicely regarding connection to kubios with mqtt
    def _checking_patient_screen(self):
        self._oled._draw_centered(["CHECKING", "USER"])

    def _added_to_database_screen(self):
        self._oled._draw_centered(["ADDED", "RECORD"])

    def _adding_patient_record_screen(self):
        self._oled._draw_centered(["ADDING", "RECORD"])

    def _register_device_screen(self):
        self._oled._draw_centered(["REGISTERING", "DEVICE"])

    def _adding_patient_screen(self):
        self._oled._draw_centered(["ADDING", "PATIENT"])

    def _mqtt_error_screen(self, lines):
        self._oled._draw_centered([lines, "PLEASE TRY AGAIN"])

    def _sending_data_screen(self):
        self._oled._draw_centered(["SENDING DATA"])

    def _waiting_result_screen(self):
        self._oled._draw_centered(["AWAITING RESULTS"])

    #Connection is handled here
    def _get_mac(self):
        #Return this Pico W's MAC address as an uppercase hex string.
        wlan = network.WLAN(network.STA_IF)
        wlan.active(True)
        return wlan.config("mac").hex().upper()

    def _connect_wlan(self, timeout_s=None):
        #Connect to Wi-Fi. Returns the wlan, or None if it did not connect in time.
        timeout_s = timeout_s or self._wifi_timeout_s
        wlan = network.WLAN(network.STA_IF)
        wlan.active(True)
        if wlan.isconnected():
            return wlan
        wlan.connect(SSID, PASSWORD)
        for _ in range(timeout_s):
            self._oled._draw_centered(["WIFI", "CONNECTING"])
            sleep(1)
            if wlan.isconnected(): #If the wifi is connected, then show user and return wlan
                self._oled._draw_centered(["WIFI", "CONNECTED"])
                sleep(2)
                self._oled._fill(0)
                self._oled._show()
                return wlan
        self._oled._draw_centered(["WIFI", "FAILED"]) #Not connected, tell the user
        return None

    def _on_message(self, topic, msg):
        #Do something fun with messages receved with mqtt
        self._state["message"] = msg
        self._state["received"] = True

    def _connect_mqtt(self, client_id):
        client = MQTTClient(client_id=client_id, server=BROKER_IP, port=BROKER_PORT)
        client.set_callback(self._on_message)
        client.connect(clean_session=True)
        return client

    def _wait_for_response(self, client, timeout_s):
        #Waits until a message arrives. Return message, None or timeout.
        start = ticks_ms()
        while ticks_diff(ticks_ms(), start) < timeout_s * self._ms_per_second:
            try:
                client.check_msg()
            except Exception as error:
                self._mqtt_error_screen(str(error))
                return None
            if self._state["received"]:
                return self._state["message"]
        return None

    def _send_request(self, publish_topic, payload, response_topic, status_screen, timeout_s, waiting_screen=None):
        self._state["message"] = None
        self._state["received"] = False
        try:
            client = self._connect_mqtt(self._get_mac())
        except Exception as error:
            self._mqtt_error_screen(str(error))
            return None
        try:
            status_screen()
            #Keep the screen updated
            client.subscribe(response_topic)
            #Important to first subscribe and then publish
            client.publish(publish_topic, json.dumps(payload))
            if waiting_screen is not None:
                waiting_screen()
            return self._wait_for_response(client, timeout_s)
        except Exception as error:
            self._mqtt_error_screen(str(error))
            return None
        finally:
            try: #Disconnect but don't crash the whole thing if doesn't for some reason.
                client.disconnect()
            except Exception:
                pass

    def _kubios_main(self, request_topic, ppi_list, timeout_s=None):
        timeout_s = timeout_s or self._kubios_timeout_s
        payload = {
            "mac": self._get_mac(),
            "type": "RRI",
            "data": ppi_list,
            "analysis": {"type": "readiness"}
        }
        return self._send_request(request_topic, payload, self._kubios_response_topic,
                                  self._sending_data_screen, timeout_s, self._waiting_result_screen)

    def _register_device(self, timeout_s=None):
        timeout_s = timeout_s or self._database_timeout_s
        payload = {"mac": self._get_mac(), "device_name": DEVICE_NAME}
        return self._send_request(self._add_device_topic, payload, self._database_response_topic,
                                  self._register_device_screen, timeout_s)

    def _add_patient(self, patient_name, timeout_s=None):
        timeout_s = timeout_s or self._database_timeout_s
        payload = {"mac": self._get_mac(), "patient_name": patient_name}
        return self._send_request(self._add_patient_topic, payload, self._database_response_topic,
                                  self._adding_patient_screen, timeout_s)

    def _add_patient_record(self, time_stamp, mean_hr, mean_ppi, rmssd, sdnn, sns, pns, patient_id,
                            timeout_s=None):
        timeout_s = timeout_s or self._database_timeout_s
        payload = {
            "mac": self._get_mac(),
            "timestamp": time_stamp,
            "mean_hr": mean_hr,
            "mean_ppi": mean_ppi,
            "rmssd": rmssd,
            "sdnn": sdnn,
            "sns": sns,
            "pns": pns,
            "patient_id": patient_id
        }
        return self._send_request(self._add_patient_record_topic, payload, self._database_response_topic,
                                  self._adding_patient_record_screen, timeout_s)

    def _list_patients(self, timeout_s=None):
        timeout_s = timeout_s or self._database_timeout_s
        payload = {"mac": self._get_mac()}
        return self._send_request(self._list_patient_topic, payload, self._database_response_topic,
                                  self._checking_patient_screen, timeout_s)