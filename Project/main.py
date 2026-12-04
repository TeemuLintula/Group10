from hardware import Encoder, Button_handler, Oled
from machine import Pin, I2C
from led import Led
import heart_rate_monitor, user_select, history
from hrv_analysis import Analysis
from kubios_analysis import KubiosAnalysis
from menu import Menu_Item, print_menu
import time
import micropython
from playanimation import play_gif
from user_manager import Users

micropython.alloc_emergency_exception_buf(200)

def run():
    oled = Oled()
    play_gif(oled, path="anim.bin", frame_count=73, frame_ms=100, skip=1)
    hrv_analysis = Analysis(oled)
    users = Users()
    kubios_analysis = KubiosAnalysis(oled)

    #Every section in menu is created here and the function it starts is assigned
    Menu = [
    Menu_Item("Heart rate", heart_rate_monitor, parameters = False, oled = oled),
    Menu_Item("HRV analysis", hrv_analysis),
    Menu_Item("Kubios", kubios_analysis),
    Menu_Item("History", history, oled = oled),
    Menu_Item("Change user", user_select, oled = oled),
    ]
    
    #button setup
    button = Pin(12, mode = Pin.IN, pull = Pin.PULL_UP)
    my_button = Button_handler()
    button.irq(handler = my_button.handler, trigger = Pin.IRQ_FALLING, hard = True)
    
    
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
        nonlocal rot
        rot = Encoder(10, 11)

        # drop anything queued while we were away
        while my_button.fifo.has_data():
            my_button.fifo.get()
        while rot.fifo.has_data():
            rot.fifo.get()
        my_button.past_click = time.ticks_ms()
        
        nonlocal users
        users = Users()

    setup_pins()
                
    #Animation setup
    anim_frame = 0
    current_time = time.ticks_ms()
    last_time = time.ticks_ms()
    
    print_menu(selected, 0, Menu, f"Hello: {users.current_user}", oled)
    
    #Operating the menu using rot encoder and animating the arrow selector
    while True:
        current_time = time.ticks_ms()
        if time.ticks_diff(current_time, last_time) >= 500:
            anim_frame = 1 - anim_frame  # frame changes from 0 to 1 or the other way
            last_time = current_time     
            print_menu(selected, anim_frame, Menu, f"Hello: {users.current_user}", oled) # Päivitetään näyttö animoituna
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
            print_menu(selected, anim_frame, Menu, f"Hello: {users.current_user}", oled)
        #Button pressing logic runs the function assigned to the menu section
        if my_button.fifo.has_data():
            my_button.fifo.get()
            if Menu[selected].parameters is None and Menu[selected]._oled is None:
                Menu[selected].program.run()
            else:
                Menu[selected].program.run(Menu[selected].parameters, Menu[selected]._oled)
            
            #When the function ends it needs to reassign all of this again
            print_menu(selected, anim_frame, Menu, f"Hello: {users.current_user}", oled)
            setup_pins()

run()



















