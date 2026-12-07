import json
import time
import network
import ntptime
from user_manager import Users
from config import SSID, PASSWORD, UNKNOWN_TIMESTAMP


class History:
    
    def __init__(self, save_file="history_data.json"):
        self._save_file = save_file
        self.save_data = {}
        self._users = Users()
        self._load()

    def _connect_wifi(self, timeout=10):
        #Connect to Wi-Fi using the credentials from config.py. Returns True when connected.
        wlan = network.WLAN(network.STA_IF)
        wlan.active(True)
        if wlan.isconnected():
            return True
        wlan.connect(SSID, PASSWORD)
        start = time.time()
        while not wlan.isconnected():
            if time.time() - start > timeout:
                return False
            time.sleep(0.5)
        return True

    def _sync_time(self):
        #Set the Pico's time from server. Returns True on success.
        if not self._connect_wifi():
            print("Wi-Fi connection failed, time not synced")
            return False
        try:
            ntptime.settime()
            return True
        except OSError:
            print("NTP request failed")
            return False

    def _get_ntp_timestamp(self):
        timezone_offset = 2
        #convert to seconds in Helsinki time
        local_seconds = time.time() + (timezone_offset * 3600)
        #Return the current time as YYYY-MM-DD HH:MM:SS from synced time.
        t = time.gmtime(local_seconds)
        return "{:04d}-{:02d}-{:02d} {:02d}:{:02d}:{:02d}".format(
            t[0], t[1], t[2], t[3], t[4], t[5]
        )

    def add_data(self, data):
        #Append a timestamped entry for the active user, cap history at 3 items, and save to disk.
        user = self._users.current_user
        userdata = self.save_data.setdefault(user, [])

        while len(userdata) >= 3:
            userdata.pop(0)

        #Sync the clock over the internet before stamping the entry.
        if self._sync_time():
            timestamp = self._get_ntp_timestamp()
        else:
            timestamp = UNKNOWN_TIMESTAMP
        print(timestamp)

        userdata.append({"timestamp": timestamp, "data": data})

        with open(self._save_file, "w") as file:
            json.dump(self.save_data, file)

    def _load(self):
        try:
            with open(self._save_file, "r") as file:
                self.save_data = json.load(file)
        except Exception:
            self.save_data = {}