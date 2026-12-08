import framebuf
from machine import Pin
from machine import I2C
from ssd1306 import SSD1306_I2C

import cloud_icon 

i2c = I2C(1, scl=Pin(15), sda=Pin(14), freq=400000)
oled_width = 128
oled_height = 64
oled = SSD1306_I2C(oled_width, oled_height, i2c)

cloud_icon = framebuf.FrameBuffer(cloud_icon.cloud_icon_bits, cloud_icon.cloud_icon_width, 
                            cloud_icon.cloud_icon_height, framebuf.MONO_HMSB)

oled.blit(cloud_icon, 10, 10)

oled.show()