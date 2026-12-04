from hardware import oled

class Menu_Item:
    def __init__ (self, text, program, parameters = None):
        self.text = text
        self.program = program
        self.parameters = parameters
def print_menu(selected, anim_frame, Menu, header):
        oled.fill(0)
        oled.text(header, 0, 0, 1)
        for i, item in enumerate(Menu):
            x = "   "
            if selected == i:
                if anim_frame == 0:
                    x = "-> "
                else:
                    x = " ->"
            oled.text(f"{x} {item.text}", 0, i + i*8 + 10, 1)
        oled.show()