from hardware import Encoder, Button_handler, Oled
from machine import Pin
import heart_rate_monitor, user_select, history
from hrv_analysis import Analysis
from kubios_analysis import KubiosAnalysis
from menu import Menu_Item, print_menu
import time
import micropython
from playanimation import play_gif
from user_manager import Users
import framebuf
import cloud_icon, heart_icon, history_icon, HRV_icon, user_icon

class Controls:

    micropython.alloc_emergency_exception_buf(200)

    #All controls including rotary encoder rotation and button are saved here
    def __init__(self):
        self._button_pin = 12
        self._encoder_pin_a = 10
        self._encoder_pin_b = 11
        self._button_stable_ms = 50       #Button delay and checking "jitter"
        self._steps_per_menu_item = 3     #Encoder steps needed to move the selection by one item
        self._arrow_blink_ms = 500        #Arrow blink

        self.button = Pin(self._button_pin, mode = Pin.IN, pull = Pin.PULL_UP)
        self.button_handler = Button_handler()
        self.encoder = Encoder(self._encoder_pin_a, self._encoder_pin_b)
        self.setup_pins()

    def setup_pins(self):
        #Wait until the button has been released and stable to avoid a double click
        stable_since = time.ticks_ms()
        while time.ticks_diff(time.ticks_ms(), stable_since) < self._button_stable_ms:
            if self.button.value() == 0:
                stable_since = time.ticks_ms()   # still pressed or bouncing, restart
        self.button.irq(handler = self.button_handler.handler, trigger = Pin.IRQ_FALLING, hard = True)
        self.encoder = Encoder(self._encoder_pin_a, self._encoder_pin_b)

        #FIFO system
        while self.button_handler.fifo.has_data():
            self.button_handler.fifo.get()
        while self.encoder.fifo.has_data():
            self.encoder.fifo.get()
        self.button_handler.past_click = time.ticks_ms()

    def wait_for_button_press(self):
        #Self explanatory. Use this whenever we need to display data until the user presses the button.
        while not self.button_handler.fifo.has_data():
            pass
        self.button_handler.fifo.get()

    def update_selection(self, steps, item_count):
        #Reads one encoder step. Returns (selected, steps), or None if the encoder has not moved.
        if not self.encoder.fifo.has_data():
            return None
        steps += self.encoder.fifo.get()
        selected = int(steps / self._steps_per_menu_item)
        #Wrap around at both ends of the menu
        if selected < 0:
            selected = item_count - 1
            steps = item_count * self._steps_per_menu_item
        if selected > item_count - 1:
            selected = 0
            steps = 0
        return selected, steps

    def choose_menu_item(self, menu_items, header, oled, selected = 0):
        #Shows a menu and waits until the button is pressed. Returns the index of the chosen item.
        steps = selected * self._steps_per_menu_item
        anim_frame = 0
        last_time = time.ticks_ms()
        print_menu(selected, anim_frame, menu_items, header, oled)
        while True:
            #Animate the arrow
            now = time.ticks_ms()
            if time.ticks_diff(now, last_time) >= self._arrow_blink_ms:
                anim_frame = 1 - anim_frame
                last_time = now
                print_menu(selected, anim_frame, menu_items, header, oled)
            #Rotating the encoder changes the selection
            selection = self.update_selection(steps, len(menu_items))
            if selection is not None:
                selected, steps = selection
                print_menu(selected, anim_frame, menu_items, header, oled)
            #Pressing the button chooses the selected menu item
            if self.button_handler.fifo.has_data():
                self.button_handler.fifo.get()
                return selected


def open_screen(item, oled, controls):
    #Runs the program assigned to a menu item, each kind of program takes different arguments
    if item.program is heart_rate_monitor:
        item.program.run(item.parameters, oled, controls)   #parameters: False = normal heart rate
    elif isinstance(item.program, Analysis):                #Analysis and KubiosAnalysis (it inherits from Analysis)
        item.program.run(controls)
    else:
        item.program.run(oled, controls)                    #history and user_select


def ask_user_if_missing(users, oled, controls):
    #This fixes an issue where data isn't saved if a user doesn't exist yet.
    if users.current_user is None:
        user_select.run(oled, controls)
        controls.setup_pins()
        users = Users()
    return users


def run():
    oled = Oled()
    #Next few lines are only for playing a startup gif. A gif->bin converter is included. Check readme.
    animation_file = "anim.bin"
    animation_frame_count = 73
    animation_frame_ms = 100
    animation_frame_skip = 1    #1 = play every frame
    play_gif(oled, path = animation_file, frame_count = animation_frame_count,
             frame_ms = animation_frame_ms, skip = animation_frame_skip)
    hrv_analysis = Analysis(oled)
    kubios_analysis = KubiosAnalysis(oled)
    
    #Icons
    cloud = framebuf.FrameBuffer(cloud_icon.cloud_icon_bits, cloud_icon.cloud_icon_width, 
                            cloud_icon.cloud_icon_height, framebuf.MONO_HMSB)
    user = framebuf.FrameBuffer(user_icon.user_icon_bits, user_icon.user_icon_width, 
                            user_icon.user_icon_height, framebuf.MONO_VLSB)
    heart = framebuf.FrameBuffer(heart_icon.heart_icon_bits, heart_icon.heart_icon_width, 
                            heart_icon.heart_icon_height, framebuf.MONO_VLSB)
    book = framebuf.FrameBuffer(history_icon.history_icon_bits, history_icon.history_icon_width, 
                            history_icon.history_icon_height, framebuf.MONO_VLSB)
    graph = framebuf.FrameBuffer(HRV_icon.HRV_icon_bits, HRV_icon.HRV_icon_width, 
                            HRV_icon.HRV_icon_height, framebuf.MONO_VLSB)
    
    #Every section in menu is created here and the program it starts is assigned
    menu_items = [
        Menu_Item("Heart rate", heart_rate_monitor, parameters = False, icon = heart),
        Menu_Item("HRV analysis", hrv_analysis, icon = graph),
        Menu_Item("Kubios", kubios_analysis, icon = cloud),
        Menu_Item("History", history, icon = book),
        Menu_Item("Change user", user_select , icon = user),
    ]

    #Button and rotary encoder setup
    controls = Controls()
    users = ask_user_if_missing(Users(), oled, controls)
    selected = 0

    while True:
        selected = controls.choose_menu_item(menu_items, f"Hello: {users.current_user}", oled, selected)
        open_screen(menu_items[selected], oled, controls)

        #When the program ends the pins need to be assigned again and the user may have changed
        controls.setup_pins()
        users = Users()

run()