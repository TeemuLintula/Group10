from hardware import Encoder, Button_handler
from machine import Pin, I2C
from menu import Menu_Item, print_menu
import user_manager, history_manager
import time
import micropython
 
micropython.alloc_emergency_exception_buf(200)
 
#Print screen when opening a file in history
def _print_hrv_result(analysis_result, my_button):
        oled.fill(0)
        for i, item in enumerate(analysis_result):
            oled.text(f"{item.text} {int(item.program)}", 0, i + i * 8 + 4, 1)
        oled.show()
 
        #Wait for button press to continue
        while True:
            if my_button.fifo.has_data():
                my_button.fifo.get()
                break
    
def run(parameter, oled): #Parameter variable from main.py logic, not used
    #Assigning users to check witch user history to look for
    users = user_manager.Users()
    history = history_manager.History()
    
    #Creating menu for Local and kubios history options and assigning a descriptive header
    header = f"{users.current_user} History"
    Menu = []
    try: #Open the current user's data from save_data and create a menu option for each saved instance
        for i, data in enumerate(history.save_data[users.current_user]):
            Menu.append(Menu_Item(data["timestamp"][5: -3], "hrv", i))
    except: #If no data for the user change the header
        header = "No data saved"
    Menu.append(Menu_Item("Return", None, 3))
    selected = 0
    
    #button setup
    button = Pin(12, mode = Pin.IN, pull = Pin.PULL_UP)
    my_button = Button_handler()
    button.irq(handler = my_button.handler, trigger = Pin.IRQ_FALLING, hard = True)
    
    #Rot encoder setup
    rot = Encoder(10, 11)
    selected = 0
    steps = 0
    
    #We use setup_pins to reassign pins when another file has assigned the pins to othre purpouse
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
    
    print_menu(selected, 0, Menu, header, oled)
    
    #Operating the menu using rot encoder and animating the arrow selector
    while True:
        current_time = time.ticks_ms()
        if time.ticks_diff(current_time, last_time) >= 500:
            anim_frame = 1 - anim_frame  # frame changes from 0 to 1 or the other way
            last_time = current_time     
            print_menu(selected, anim_frame, Menu, header, oled) # Päivitetään näyttö animoituna
        #Rotating changes the selection every 3 physical steps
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
            print_menu(selected, anim_frame, Menu, header, oled)
        #Button pressing logic
        if my_button.fifo.has_data():
            try:
                my_button.fifo.get()
                #It opens the selected data from history, converts it in Menu_Items and calls print_hrv_results to display the results on screen
                data = history.save_data[users.current_user][selected]["data"]
                results = [Menu_Item("Mean PPI:" ,data["Mean PPI"]),
                           Menu_Item("Mean HR:", data["Mean HR"]),
                           Menu_Item("SDNN:", data["SDNN"]),
                           Menu_Item("RMSSD:", data["RMSSD"])]
                _print_hrv_result(results, my_button)
                
                #After closing the results screen buttons need to be reassigned
                setup_pins()
                print_menu(selected, anim_frame, Menu, header, oled)
            except:
                #exit if no data
                break
 
 
 
 
 
 
 
 
 
 
 
 
 
 