import micropython
from config import OLED_Width, OLED_Height

micropython.alloc_emergency_exception_buf(200)


def _signal_to_y(value, minval, maxval, graph_height):
    #Converts a sample to a row on the screen: the highest value is at the top (row 1)
    span = maxval - minval
    if span == 0:
        span = 1   #flat signal (no finger on the sensor), avoid dividing by zero
    y = int(graph_height - ((value - minval) / span * graph_height))
    return max(1, min(graph_height, y))   # keep the line inside the graph area


def run(value, previous_value, maxval, minval, heart_rate_or_countdown, is_hrv_measurement, oled):
    graph_height = 55           #the signal is drawn above the text row
    text_row_y = 56             #the bottom row shows the heart rate or the countdown
    text_row_height = OLED_Height - graph_height

    if previous_value is None:
        previous_value = value
    previous = _signal_to_y(previous_value, minval, maxval, graph_height)
    current = _signal_to_y(value, minval, maxval, graph_height)
    x = OLED_Width - 1

    #Scrolls the screen left, clears the column on the right, draws a line from the previous to the current
    #location so there are no gaps left in the graph
    oled._scroll(-1, 0)
    oled._fill_rect(x, 0, 1, OLED_Height, 0)
    oled._line(x, previous, x, current, 1)

    #Clears the bottom of the screen for text
    oled._fill_rect(0, graph_height, OLED_Width, text_row_height, 0)
    if is_hrv_measurement: #HRV analysis shows how many seconds of data collection are left
        oled._text(f"Measuring: {heart_rate_or_countdown}", 0, text_row_y, 1)
    else: #The normal heart rate monitor shows the current heart rate
        oled._text(f"HR: {heart_rate_or_countdown}", 0, text_row_y, 1)
    oled._show()


def calibrating(oled):
    oled._show_text("CALIBRATING...")