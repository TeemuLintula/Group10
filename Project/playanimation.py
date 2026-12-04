# gif_player.py (diagnostic)
import time
import os
from config import OLED_Width, OLED_Height

_FRAME_BYTES = (OLED_Width // 8) * OLED_Height  # In our case 1024
 
 
def play_gif(oled, path="anim.bin", frame_count=0, frame_ms=100, skip=2):
    print("play_gif start: frames", frame_count, "skip", skip)
    print("file size:", os.stat(path)[6], "expected:", frame_count * _FRAME_BYTES)
    print("buffer len:", len(oled._buffer))
    print(os.stat("anim.bin")[6])  # expect 74752
 
    if frame_count <= 0:
        print("frame_count is 0, nothing to play")
        return
 
    shown = 0
    with open(path, "rb") as f:
        for i in range(frame_count):
            if i % skip != 0:
                f.seek(_FRAME_BYTES, 1)
                continue
 
            start = time.ticks_ms()
            n = f.readinto(oled._buffer)
            if n != _FRAME_BYTES:
                print("stopped at frame", i, "read", n, "bytes")
                break
            
            oled._fill_rect(0, 48, 128, 16, 0)
            oled._text("METROMONITOR", 16, 48, 1)
            oled._text("ACTIVATING", 28, 56, 1)
            oled._show()
            shown += 1
 
            elapsed = time.ticks_diff(time.ticks_ms(), start)
            if elapsed < frame_ms:
                time.sleep_ms(frame_ms - elapsed)
 
    print("play_gif done, shown", shown, "frames")
 
 