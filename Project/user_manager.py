import json
import os

class Users:
    def __init__(self, save_file="profiles.json"):
        self.save_file = save_file
        self.userlist = []
        self.current_user = None

        self.load()

    def add_user(self, name):
        self.userlist.append(name)
        self.current_user = name
        self.save()

    def save(self):
        data_to_save = {
            "recent": self.current_user,
            "profiles": self.userlist
            }

        with open(self.save_file, "w") as file:
            json.dump(data_to_save, file)
            file.flush()

    def load(self):
        if self.save_file in os.listdir():
            try:
                with open(self.save_file, "r") as data:
                    saved = json.load(data)

                self.userlist = saved.get("profiles", [])   # a damaged file may lack the key
                self.current_user = saved.get("recent")
            except (ValueError, OSError, AttributeError):
                print("Error")
        self.save()

    def select_user(self, name):
        if name not in self.userlist:
            print(f"Username {name} not found")
            return False
        self.current_user = name
        self.save()
        return True