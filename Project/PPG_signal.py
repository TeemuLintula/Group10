
import micropython

micropython.alloc_emergency_exception_buf(200)


def run(value, previous_value, maxval, minval, HR, HRV, oled):
    
    previous = int(55 - ((previous_value - minval) / (maxval - minval) * 55))
    current = int(55 - ((value - minval) / (maxval - minval) * 55))
    if current == 0:
        current = 1
    x = 127
    
    oled._scroll(-1, 0)
    oled._fill_rect(127, 0, 1, 64, 0)
    oled._line(x, previous, x, current, 1)
    oled._fill_rect(0, 55, 128, 9, 0)
    if HRV == False:
        oled._text(f"HR: {HR}", 0, 56, 1)
    else:
        oled._text(f"Measuring: {HR}", 0, 56, 1)

    
    oled._show()

def calibrating(oled):
    
    oled._fill(0)
    oled._text("CALIBRATING...", 7, 32, 1)
    oled._show()