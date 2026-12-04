from hardware import Encoder, Button_handler
from machine import Pin, I2C
from led import Led
import heart_rate_monitor, hrv_analysis
from menu import Menu_Item, print_menu
import user_manager
import time
import micropython

micropython.alloc_emergency_exception_buf(200)
def run(parameter ,oled):
    #Every user is added to the menu and add user and return options are added too
    users = user_manager.Users()
    def update_menu():
        Menu = []
        for user in users.userlist:
            Menu.append(Menu_Item(user, user_manager, "select"))
        if len(users.userlist) < 5:
            Menu.append(Menu_Item("Add new user", user_manager, "add"))
        return Menu
    #button setup
    button = Pin(12, mode = Pin.IN, pull = Pin.PULL_UP)
    my_button = Button_handler()
    button.irq(handler = my_button.handler, trigger = Pin.IRQ_FALLING, hard = True)
    Menu = update_menu()
    
    #Rot encoder setup
    rot = Encoder(10, 11)
    selected = 0
    steps = 0
    
    def setup_pins():
        # wait until the button has been released and stable for 50 ms
        stable_since = time.ticks_ms()
        while time.ticks_diff(time.ticks_ms(), stable_since) < 50:
            if button.value() == 0:
                stable_since = time.ticks_ms()   # still pressed or bouncing, restart

        # now re-attach the handler to your existing objects
        button.irq(handler=my_button.handler, trigger=Pin.IRQ_FALLING, hard=True)

        # drop anything queued while we were away
        while my_button.fifo.has_data():
            my_button.fifo.get()
        while rot.fifo.has_data():
            rot.fifo.get()
        my_button.past_click = time.ticks_ms()
    setup_pins()
                
    #Animation setup
    anim_frame = 0
    current_time = time.ticks_ms()
    last_time = time.ticks_ms()
    
    print_menu(selected, 0, Menu, "select user", oled)
    
    #Operating the menu using rot encoder and animating the arrow selector
    while True:
        current_time = time.ticks_ms()
        if time.ticks_diff(current_time, last_time) >= 500:
            anim_frame = 1 - anim_frame  # frame changes from 0 to 1 or the other way
            last_time = current_time     
            print_menu(selected, anim_frame, Menu, "select user", oled) # Päivitetään näyttö animoituna
        #Rotating changes the selection every 3 steps
        if rot.fifo.has_data():
            step = rot.fifo.get()
            steps += step
            selected = int(steps / 3)
            if selected < 0:
                selected = len(Menu) -1
                steps = len(Menu) * 3
            if selected > len(Menu) -1:
                selected = 0
                steps = 0
            print_menu(selected, anim_frame, Menu, "select user", oled)
        #Button pressing logic runs the function assigned to the menu section
        if my_button.fifo.has_data():
            my_button.fifo.get()
            if Menu[selected].parameters == "add":
                users.add_user(f"User{str(len(users.userlist) + 1)}")
            else:
                users.select_user(Menu[selected].text)
                break
            
            Menu = update_menu()
            print_menu(selected, anim_frame, Menu, "select user", oled)

















