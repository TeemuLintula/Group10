from machine import Pin, I2C, ADC
from fifo import Fifo
from led import Led
import time
from piotimer import Piotimer
import micropython
from ssd1306 import SSD1306_I2C
micropython.alloc_emergency_exception_buf(200)

#OLED screen configuration
class Oled:
    def __init__(self):
        self._i2c = I2C(1, scl=Pin(15), sda=Pin(14), freq=400000)
        self._oled = SSD1306_I2C(128, 64, self._i2c)
        self._buffer = self._oled.buffer

    def _fill(self, color):
        self._oled.fill(color)

    def _text(self, string, x, y, color=1):
        self._oled.text(string, x, y, color)

    def _show(self):
        self._oled.show()
    def _fill_rect(self, x, y, length, width, color):
        self._oled.fill_rect(x, y, length, width, color)
    # ---------- Centering helper ----------
    def _draw_centered(self, lines):
        # Draw one or more lines centered horizontally and vertically on the 128x64 OLED.
        # Each character is 8 px wide and 8 px tall; lines are spaced 10 px apart.
        disp = self._oled
        width, height = 128, 64
        line_height = 10
        total_height = len(lines) * line_height - 2
        y = (height - total_height) // 2

        disp.fill(0)
        for line in lines:
            text = str(line)  # Convert to string just to be sure
            x = max((width - len(line) * 8) // 2, 0)
            disp.text(text, x, y, 1)
            y += line_height
        disp.show()

    def _show_text(self, lines):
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
#Interrupt for the button
class Button_handler:
    def __init__(self):
        self.past_click = 0
        self.delay = 300
        self.fifo = Fifo(30, typecode = 'i')
        
    def handler(self, pin):
        now = time.ticks_ms()
        if time.ticks_diff(now, self.past_click) > self.delay: #If a click is register, check if the time difference between them is larger than the delay period
            if pin.value()== 0: #Only add data in fifo if the current button value is 0
                self.past_click = now
                self.fifo.put(1)
                
#Heart rate sensor
class HR_sensor:
    def __init__(self, adc_pin):
        self.adc = ADC(Pin(adc_pin, Pin.IN))
        self.fifo = Fifo(size=300, typecode='i')
        self.tmr = Piotimer(freq=250, callback=self.adc_callback)
        self.active = True

    def adc_callback(self, tmr):
        if self.active:
            self.fifo.put(self.adc.read_u16())
    
    def stop_timer(self):
        self.active = False
        if self.tmr is not None:
            self.tmr.deinit()
            self.tmr = None