import json
from hardware import oled
import network
from time import sleep, localtime
from umqtt.simple import MQTTClient
from hrv_analysis import Analysis
from config import SSID, PASSWORD, BROKER_IP, BROKER_PORT
 
 
# ---------- Shared state ----------
# Updated by the MQTT callback and read by kubios_main().
class MQTT:
    def __init__(self):
        self._KUBIOS_RESPONSE_TOPIC = b"kubios/response"
        self._KUBIOS_REQUEST_TOPIC = b"kubios/request"
        self._ADD_DEVICE_TOPIC = b"database/devices/add"
        self._ADD_PATIENT_TOPIC = b"database/patients/add"
        self._LIST_PATIENT_TOPIC = b"database/patients/list"
        self._ADD_PATIENT_RECORD_TOPIC = b"database/records/add"
        self._DATABASE_RESPONSE_TOPIC = b"database/response"
        self._state = {
            "message": None,
            "received": False,
        }
 
    # ---------- Centering helper ----------
    def _draw_centered(self, lines, display=None):
        # Draw one or more lines centered horizontally and vertically on the 128x64 OLED.
        # Each character is 8 px wide and 8 px tall; lines are spaced 10 px apart.
        disp = display if display else oled
        width, height = 128, 64
        line_height = 10
        total_height = len(lines) * line_height - 2
        y = (height - total_height) // 2
 
        disp.fill(0)
        for line in lines:
            x = max((width - len(line) * 8) // 2, 0)
            disp.text(line, x, y, 1)
            y += line_height
        disp.show()
    def _checking_patient_screen(self):
        self._draw_centered(["CHECKING", "USER"])
 
    def _added_to_database_screen(self):
        self._draw_centered(["ADDED", "RECORD"])
 
    def _adding_patient_record_screen(self):
        self._draw_centered(["ADDING", "RECORD"])
        
    def _register_device_screen(self):
        self._draw_centered(["REGISTERING", "DEVICE"])
 
    def _adding_patient_screen(self):
        self._draw_centered(["ADDING", "PATIENT"])
 
    def _connecting_to_mqtt_screen(self):
        self._draw_centered(["CONNECTING", "TO MQTT"])
 
    def _mqtt_error_screen(self, lines):
        self._draw_centered([lines, "PLEASE TRY AGAIN"])
 
    def _sending_data_screen(self):
        self._draw_centered(["SENDING DATA"])
 
    def _sending_record_screen(self):
        self._draw_centered(["SENDING RECORD"])
 
    def _sending_data_error_screen(self, lines):
        self._draw_centered([lines, "PLEASE TRY AGAIN"])
 
    def _get_mac(self):
        # Return this Pico W's MAC address as an uppercase hex string.
        wlan = network.WLAN(network.STA_IF)
        wlan.active(True)
        return wlan.config("mac").hex().upper()
 
    def _waiting_result_screen(self):
        self._draw_centered(["AWAITING RESULTS"])
 
    def _waiting_result_error_screen(self, lines):
        self._draw_centered([lines, "PLEASE TRY AGAIN"])
 
    def _show_text(self, oled, lines):
        self._draw_centered([lines], display=oled)
 
    def _connect_wlan(self, oled):
        # Connect to Wi-Fi in station mode and block until connected.
        wlan = network.WLAN(network.STA_IF)
        wlan.active(True)
        wlan.connect(SSID, PASSWORD)
 
        while not wlan.isconnected():
            self._draw_centered(["WIFI", "CONNECTING"], display=oled)
            sleep(1)
 
        self._draw_centered(["WIFI", "CONNECTED"], display=oled)
        sleep(2)
        oled.fill(0)
        oled.show()
 
        return wlan
    def _add_to_database_success_screen(self):
        oled.fill(0)
        oled.text("Added record", 16, 24, 1)
        oled.show()
 
 
    def _on_message(self,topic, msg):
        #Callback invoked by check_msg() when a subscribed message arrives.
        self._state["message"] = msg
        self._state["received"] = True
 
 
    def _connect_mqtt(self, client_id):
        """Create and connect an MQTT client to the broker."""
        client = MQTTClient(client_id=client_id, server=BROKER_IP, port=BROKER_PORT)
        client.set_callback(self._on_message)
        client.connect(clean_session=True)
        return client
 
    def _kubios_main(self, request_topic, ppi_list, timeout_s=10):
        self._state["message"] = None
        self._state["received"] = False
        #get mac address
        mac_address = self._get_mac()
        #build the payload for kubios
        payload = {
            "mac": mac_address,
            "type": "RRI",
            "data": ppi_list,
            "analysis": {"type": "readiness"}
        }
        #Connecting to mqtt
        try:
            client = self._connect_mqtt(mac_address)
        except Exception as e:
            self._mqtt_error_screen(lines=e)
            print("error mqtt")
            return None
 
        try:
            #Alert the user that we are sending the data
            self._sending_data_screen()
            # Subscribe before publishing so the response isn't missed.
            client.subscribe(self._KUBIOS_RESPONSE_TOPIC)
            print("Subscribed to", self._KUBIOS_RESPONSE_TOPIC)
            try:
                client.publish(request_topic, json.dumps(payload))
                print("Sent Kubios request to", request_topic)
            except Exception as e:
                self._sending_data_error_screen(lines=e)
                return None
 
            self._waiting_result_screen()
            for _ in range(timeout_s):
                try:
                    client.check_msg()
                except Exception as e:
                    self._waiting_result_error_screen(lines=e)
                if self._state["received"]:
                    return self._state["message"]
                sleep(1)
 
            print("No response within {} seconds".format(timeout_s))
            return None
        except:
            pass
        finally:
            client.disconnect()
    def _register_device(self, timeout_s=5):
        #Set state to did not recieved
        self._state["message"] = None
        self._state["received"] = False
        # mac address
        mac_address = self._get_mac()
        #Build payload
        payload = {
            "mac": self._get_mac(),
            "device_name": "Metromonitor 790 Pro Max"
        }
        #connect to mqtt
        try:
            client = self._connect_mqtt(mac_address)
        except Exception as e:
            self._mqtt_error_screen(lines=e)
            return None
 
        try:
            #Alert the user that we are registering the device
            self._register_device_screen()
            # Subscribe before publishing so the response isn't missed.
            client.subscribe(self._DATABASE_RESPONSE_TOPIC)
            try:
                client.publish(self._ADD_DEVICE_TOPIC, json.dumps(payload))
            except Exception as e:
                self._sending_data_error_screen(lines=e)
                return None
            for _ in range(timeout_s):
                try:
                    client.check_msg()
                except Exception as e:
                    self._waiting_result_error_screen(lines=e)
                if self._state["received"]:
                    return self._state["message"]
                sleep(1)
            self._show_text(oled, "Timeout")
        except:
            pass
        finally:
            client.disconnect()
 
 
    def _add_patient(self, patient_name, timeout_s=5):
        self._state["message"] = None
        self._state["received"] = False
        # mac address
        mac_address = self._get_mac()
        # Build payload
        payload = {
            "mac": self._get_mac(),
            "patient_name": patient_name
        }
 
        # connect to mqtt
        try:
            client = self._connect_mqtt(mac_address)
        except Exception as e:
            self._mqtt_error_screen(lines=e)
            return None
 
        try:
            # Alert the user that we are registering the device
            self._adding_patient_screen()
            # Subscribe before publishing so the response isn't missed.
            client.subscribe(self._DATABASE_RESPONSE_TOPIC)
            try:
                client.publish(self._ADD_PATIENT_TOPIC, json.dumps(payload))
            except Exception as e:
                self._sending_data_error_screen(lines=e)
                return None
            for _ in range(timeout_s):
                try:
                    client.check_msg()
                except Exception as e:
                    self._waiting_result_error_screen(lines=e)
                if self._state["received"]:
                    return self._state["message"]
                sleep(1)
            self._show_text(oled, "Timeout")
        except:
            pass
        finally:
            client.disconnect()
    def _add_patient_record(self, time_stamp, mean_hr, mean_ppi, rmssd, sdnn, sns, pns, patient_id, timeout_s=5):
        self._state["message"] = None
        self._state["received"] = False
        # mac address
        mac_address = self._get_mac()
        # Build payload
        payload = {
              "mac": mac_address,
              "timestamp": time_stamp,
              "mean_hr": mean_hr,
              "mean_ppi": mean_ppi,
              "rmssd": rmssd,
              "sdnn": sdnn,
              "sns": sns,
              "pns": pns,
              "patient_id": patient_id
        }
        # connect to mqtt
        try:
            client = self._connect_mqtt(mac_address)
        except Exception as e:
            self._mqtt_error_screen(lines=e)
            return None
 
        try:
            # Alert the user that we are registering the device
            self._adding_patient_record_screen()
            # Subscribe before publishing so the response isn't missed.
            client.subscribe(self._DATABASE_RESPONSE_TOPIC)
            try:
                client.publish(self._ADD_PATIENT_RECORD_TOPIC, json.dumps(payload))
            except Exception as e:
                self._sending_data_error_screen(lines=e)
                return None
            for _ in range(timeout_s):
                try:
                    client.check_msg()
                except Exception as e:
                    self._waiting_result_error_screen(lines=e)
                if self._state["received"]:
                    return self._state["message"]
                sleep(1)
            self._show_text(oled, "Timeout")
        except:
            pass
        finally:
            client.disconnect()
    def _list_patients(self, timeout_s=5):
        self._state["message"] = None
        self._state["received"] = False
        # mac address
        mac_address = self._get_mac()
        # Build payload
        payload = {
            "mac": mac_address
        }
        # connect to mqtt
        try:
            client = self._connect_mqtt(mac_address)
        except Exception as e:
            self._mqtt_error_screen(lines=e)
            return None
 
        try:
            # Alert the user that we are registering the device
            self._checking_patient_screen()
            # Subscribe before publishing so the response isn't missed.
            client.subscribe(self._DATABASE_RESPONSE_TOPIC)
            try:
                client.publish(self._LIST_PATIENT_TOPIC, json.dumps(payload))
            except Exception as e:
                self._sending_data_error_screen(lines=e)
                return None
            for _ in range(timeout_s):
                try:
                    client.check_msg()
                except Exception as e:
                    self._waiting_result_error_screen(lines=e)
                if self._state["received"]:
                    return self._state["message"]
                sleep(1)
            self._show_text(oled, "Timeout")
        except:
            print("this happened")
            pass
        finally:
            client.disconnect()
 
 