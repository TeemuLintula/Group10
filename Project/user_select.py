import user_manager
from menu import Menu_Item


def _build_menu(users, max_users, add_user_parameter):
    #Every user is a menu item, "Add new user" is the last item while there is room for more users
    menu_items = [Menu_Item(user, user_manager, "select") for user in users.userlist]
    if len(users.userlist) < max_users:
        menu_items.append(Menu_Item("Add new user", user_manager, add_user_parameter))
    return menu_items


def run(oled, controls):
    header = "select user"
    max_users = 5                       #all users fit on the screen with the "Add new user" row
    add_user_parameter = "add"          #parameter of the "Add new user" menu item

    users = user_manager.Users()
    controls.setup_pins()
    selected = 0
    while True:
        menu_items = _build_menu(users, max_users, add_user_parameter)
        selected = min(selected, len(menu_items) - 1)
        selected = controls.choose_menu_item(menu_items, header, oled, selected)
        chosen = menu_items[selected]
        if chosen.parameters == add_user_parameter:
            #We wanted a keyboard for typing the name but did not have time, so users are numbered
            users.add_user(f"User{len(users.userlist) + 1}")
        else:
            users.select_user(chosen.text)
            return