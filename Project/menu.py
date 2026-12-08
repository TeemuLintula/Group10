class Menu_Item:
    def __init__(self, text, program, parameters=None, icon=None):
        self.text = text
        self.program = program
        self.parameters = parameters
        self.icon = icon


def _draw_lines(oled, lines, icons, top_y):
    line_height_px = 9

    for i, line in enumerate(lines):
        #Calculates what pixel the next line is
        y = top_y + i * line_height_px

        oled._text(line, 0, y, 1)
        #Adds the icon if there is one
        if icons[i] is not None:
            oled._blit(icons[i], 24, y)


def print_menu(selected, anim_frame, menu_items, header, oled):
    # Header on top, one row per item, an animated arrow in front of the selected item
    menu_top_y = 10             # first menu row, below the header
    rows = []
    icons = []
    for i, item in enumerate(menu_items):
        arrow = "   " #There arrow only on the selected others are left empty
        if selected == i:
            arrow = "-> " if anim_frame == 0 else " ->"
        rows.append(f"{arrow} {item.text}")
        icons.append(item.icon)
        
    oled._fill(0)
    oled._text(header, 0, 0, 1)
    _draw_lines(oled, rows, icons, menu_top_y)
    oled._show()


def print_lines(oled, lines, top_y=0):
    # Clears the screen and writes every line under the previous one
    oled._fill(0)
    _draw_lines(oled, lines, top_y)
    oled._show()


def print_hrv_results(oled, results):
    # results is a dict with the keys below (live analysis and saved history use the same format)
    results_top_y = 4           # first row of a results screen
    result_keys = ("Mean PPI", "Mean HR", "SDNN", "RMSSD")   # order of the rows on a results screen
    lines = [f"{key}: {int(results[key])}" for key in result_keys]
    print_lines(oled, lines, results_top_y)