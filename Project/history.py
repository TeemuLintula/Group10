from menu import Menu_Item, print_hrv_results
import user_manager, history_manager


def run(oled, controls):
    users = user_manager.Users()
    history = history_manager.History()
    entries = history.save_data.get(users.current_user, [])
    header = f"{users.current_user} History" if entries else "No data saved"

    #One menu item per saved measurement, labelled with its date and time down to the minute
    #("YYYY-MM-DD HH:MM:SS" cut to "MM-DD HH:MM"), and "Return" as the last item
    menu_items = [Menu_Item(entry["timestamp"][5:-3], "hrv") for entry in entries]
    menu_items.append(Menu_Item("Return", None))

    controls.setup_pins()
    selected = 0
    while True:
        selected = controls.choose_menu_item(menu_items, header, oled, selected)
        if selected == len(menu_items) - 1:
            return   # "Return" was chosen
        #Show the saved results until the button is pressed
        print_hrv_results(oled, entries[selected]["data"])
        controls.wait_for_button_press()
        controls.setup_pins()