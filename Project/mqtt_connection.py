import json
import network
from time import sleep
from umqtt.simple import MQTTClient
from config import SSID, PASSWORD, BROKER_IP, BROKER_PORT
 
 
# ---------- Shared state ----------
# Updated by the MQTT callback and read by kubios_main().
class MQTT:
    def __init__(self, oled):
        self._kubios_response_topic = b"kubios/response"
        self._kubios_request_topic = b"kubios/request"
        self._add_device_topic = b"database/devices/add"
        self._add_patient_topic = b"database/patients/add"
        self._list_patient_topic = b"database/patients/list"
        self._add_patient_record_topic = b"database/records/add"
        self._database_response_topic = b"database/response"
        self._oled = oled
        self._state = {
            "message": None,
            "received": False,
        }
 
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
 
    def _connecting_to_mqtt_screen(self):
        self._oled._draw_centered(["CONNECTING", "TO MQTT"])
 
    def _mqtt_error_screen(self, lines):
        self._oled._draw_centered([lines, "PLEASE TRY AGAIN"])
 
    def _sending_data_screen(self):
        self._oled._draw_centered(["SENDING DATA"])
 
    def _sending_record_screen(self):
        self._oled._draw_centered(["SENDING RECORD"])
 
    def _sending_data_error_screen(self, lines):
        self._oled._draw_centered([lines, "PLEASE TRY AGAIN"])
 
    def _get_mac(self):
        # Return this Pico W's MAC address as an uppercase hex string.
        wlan = network.WLAN(network.STA_IF)
        wlan.active(True)
        return wlan.config("mac").hex().upper()
 
    def _waiting_result_screen(self):
        self._oled._draw_centered(["AWAITING RESULTS"])
 
    def _waiting_result_error_screen(self, lines):
        self._oled._draw_centered([lines, "PLEASE TRY AGAIN"])
 
    def _show_text(self, lines):
        self._oled._draw_centered([lines])
 
    def _connect_wlan(self, timeout_s=10):
        # Connect to Wi-Fi in station mode and block until connected.
        wlan = network.WLAN(network.STA_IF)
        wlan.active(True)
        wlan.connect(SSID, PASSWORD)
        #For 10 seconds
        for second in range(timeout_s):
            self._oled._draw_centered(["WIFI", "CONNECTING"])
            sleep(1)
            if wlan.isconnected(): #If the wifi is connected, then show user and return wlan
                self._oled._draw_centered(["WIFI", "CONNECTED"])
                sleep(2)
                self._oled._fill(0)
                self._oled._show()
                return wlan
        else: #If it is not connected then tell user then return None
            self._oled._draw_centered(["WIFI", "FAILED"])
            return None

    def _on_message(self,topic, msg):
        #Callback invoked by check_msg() when a subscribed message arrives.
        self._state["message"] = msg
        self._state["received"] = True
 
 
    def _connect_mqtt(self, client_id):
        #Create and connect an MQTT client to the broker.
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
            return None
 
        try:
            #Alert the user that we are sending the data
            self._sending_data_screen()
            # Subscribe before publishing so the response isn't missed.
            client.subscribe(self._kubios_response_topic)
            try: #Try to publish to the topic
                client.publish(request_topic, json.dumps(payload))
            except Exception as e:
                self._sending_data_error_screen(lines=e)
                return None
 
            self._waiting_result_screen()
            for second in range(timeout_s): #For second in timeout range
                try:
                    client.check_msg()
                except Exception as e: #Fails then return None
                    self._waiting_result_error_screen(lines=e)
                    return None
                if self._state["received"]:
                    return self._state["message"]
                sleep(1)
            return None
        except:
            pass
        finally:
            try: #try to disconnect, if already disconnected then silently fail
                client.disconnect()
            except:
                pass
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
            client.subscribe(self._database_response_topic)
            try:
                client.publish(self._add_device_topic, json.dumps(payload))
            except Exception as e:
                self._sending_data_error_screen(lines=e)
                return None
            for second in range(timeout_s):
                try:
                    client.check_msg()
                except Exception as e:
                    self._waiting_result_error_screen(lines=e)
                    return None
                if self._state["received"]:
                    return self._state["message"]
                sleep(1)
            return None
        except:
            pass
        finally:
            try:
                client.disconnect()
            except:
                pass
 
 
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
            client.subscribe(self._database_response_topic)
            try:
                client.publish(self._add_patient_topic, json.dumps(payload))
            except Exception as e:
                self._sending_data_error_screen(lines=e)
                return None
            for second in range(timeout_s):
                try:
                    client.check_msg()
                except Exception as e:
                    self._waiting_result_error_screen(lines=e)
                    return None
                if self._state["received"]:
                    return self._state["message"]
                sleep(1)
            return None
        except:
            pass
        finally:
            try:
                client.disconnect()
            except:
                pass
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
            client.subscribe(self._database_response_topic)
            try:
                client.publish(self._add_patient_record_topic, json.dumps(payload))
            except Exception as e:
                self._sending_data_error_screen(lines=e)
                return None
            for second in range(timeout_s):
                try:
                    client.check_msg()
                except Exception as e:
                    self._waiting_result_error_screen(lines=e)
                    return None
                if self._state["received"]:
                    return self._state["message"]
                sleep(1)
            return None
        except:
            pass
        finally:
            try:
                client.disconnect()
            except:
                pass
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
            client.subscribe(self._database_response_topic)
            try:
                client.publish(self._list_patient_topic, json.dumps(payload))
            except Exception as e:
                self._sending_data_error_screen(lines=e)
                return None
            for second in range(timeout_s):
                try:
                    client.check_msg()
                except Exception as e:
                    self._waiting_result_error_screen(lines=e)
                if self._state["received"]:
                    return self._state["message"]
                sleep(1)
            return None
        except:
            pass
        finally:
            try:
                client.disconnect()
            except:
                pass
 
 