from machine import Pin, I2C, ADC
from fifo import Fifo
import time
from piotimer import Piotimer
import micropython
from ssd1306 import SSD1306_I2C
from config import OLED_Width, OLED_Height, CHAR_SIZE_PX, LINE_SPACING_PX, OLED_I2C_FREQ
micropython.alloc_emergency_exception_buf(200)

#OLED screen configuration
class Oled:
    def __init__(self):
        self._i2c = I2C(1, scl=Pin(15), sda=Pin(14), freq=OLED_I2C_FREQ)
        self._oled = SSD1306_I2C(OLED_Width, OLED_Height, self._i2c)
        self._buffer = self._oled.buffer
    
    def _blit(self, source, x, y, key=-1):
        self._oled.blit(source, x, y, key)

    def _fill(self, color):
        self._oled.fill(color)

    def _text(self, string, x, y, color=1):
        self._oled.text(string, x, y, color)

    def _show(self):
        self._oled.show()

    def _fill_rect(self, x, y, length, width, color):
        self._oled.fill_rect(x, y, length, width, color)

    def _draw_centered(self, lines):
        #This one is also self-explanatory. Draws a "line" of text so it's centered on the screen. See config.py for details.
        #Draw one or more lines centered horizontally and vertically on the OLED.
        #Lines can be any object (for example an exception), they are converted to text and cut to fit the screen.
        max_chars = OLED_Width // CHAR_SIZE_PX
        total_height = len(lines) * LINE_SPACING_PX - (LINE_SPACING_PX - CHAR_SIZE_PX)
        y = (OLED_Height - total_height) // 2

        self._oled.fill(0)
        for line in lines:
            text = str(line)[:max_chars]
            x = (OLED_Width - len(text) * CHAR_SIZE_PX) // 2
            self._oled.text(text, x, y, 1)
            y += LINE_SPACING_PX
        self._oled.show()


    #USE THIS WHENEVER PRINTING ANY WORDS ONTO THE SCREEN
    def _show_text(self, lines):
        #Accepts text or list of text
        if isinstance(lines, list):
            self._draw_centered(lines)
        else:
            self._draw_centered([lines])

    def _scroll(self, x, y):
        self._oled.scroll(x, y)

    def _line(self, x1, y1, x2, y2, color):
        self._oled.line(x1, y1, x2, y2, color)

#Interrupt for the rotary encoder
class Encoder:
    def __init__(self, rot_a, rot_b):
        self.a = Pin(rot_a, mode = Pin.IN)
        self.b = Pin(rot_b, mode = Pin.IN)
        self.fifo = Fifo(30, typecode = 'i')
        self.a.irq(handler = self.handler, trigger = Pin.IRQ_RISING, hard = True)
    def handler(self, pin):
        if self.b():
            self.fifo.put(-1)
        else:
            self.fifo.put(1)

#Interrupt for the button. This was a pain in the backside. Please do not break this (again)
class Button_handler:
    def __init__(self):
        self.past_click = 0
        self.delay = 300
        self.fifo = Fifo(30, typecode = 'i')

    def handler(self, pin):
        now = time.ticks_ms()
        if time.ticks_diff(now, self.past_click) > self.delay:
            if pin.value()== 0:
                self.past_click = now
                self.fifo.put(1)

#Heart rate sensor
class HR_sensor:
    sample_rate_hz = 250 #heart rate sensor runs at 250hz

    def __init__(self, adc_pin):
        self.adc = ADC(Pin(adc_pin, Pin.IN))
        self.fifo = Fifo(size=300, typecode='i')
        self.tmr = Piotimer(freq=self.sample_rate_hz, callback=self.adc_callback)
        self.active = True

    def adc_callback(self, tmr):
        if self.active:
            self.fifo.put(self.adc.read_u16())

    def stop_timer(self):
        self.active = False
        if self.tmr is not None:
            self.tmr.deinit()
            self.tmr = None