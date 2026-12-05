import time
import os
from config import OLED_Width, OLED_Height


def play_gif(oled, path="anim.bin", frame_count=0, frame_ms=100, skip=2):

    _frame_bytes = (OLED_Width // 8) * OLED_Height  # In our case 1024
    _caption_y = 48             # the caption is drawn over the bottom 16 rows of every frame
    _caption_height = 16

    if frame_count <= 0:
        print("frame_count is 0, nothing to play")
        return
    try:
        file_size = os.stat(path)[6]
    except OSError:
        print("animation file not found:", path)   # the program works without the animation
        return
    print("play_gif start: frames", frame_count, "skip", skip)
    print("file size:", file_size, "expected:", frame_count * _frame_bytes)
    skip = max(skip, 1)

    shown = 0
    with open(path, "rb") as f:
        for frame in range(frame_count):
            if frame % skip != 0:
                f.seek(_frame_bytes, 1)
                continue

            start = time.ticks_ms()
            n = f.readinto(oled._buffer)
            if n != _frame_bytes:
                print("stopped at frame", frame, "read", n, "bytes")
                break

            oled._fill_rect(0, _caption_y, OLED_Width, _caption_height, 0)
            oled._text("METROMONITOR", 16, 48, 1)
            oled._text("ACTIVATING", 28, 56, 1)
            oled._show()
            shown += 1

            elapsed = time.ticks_diff(time.ticks_ms(), start)
            if elapsed < frame_ms:
                time.sleep_ms(frame_ms - elapsed)

    print("play_gif done, shown", shown, "frames")
