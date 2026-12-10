"""Camera inspection destinations the player has actually encountered."""
from pico2d import draw_rectangle
from rooms import ROOMS
from ui import text, text_centered


def buttons(rooms):
    rows = [(room, (240, 385 - index * 65, 720, 435 - index * 65))
            for index, room in enumerate(rooms)]
    return rows + [('cancel', (370, 155, 590, 200))]


def button_at(x, y, rooms):
    return next((name for name, (left, bottom, right, top) in buttons(rooms)
                 if left <= x <= right and bottom <= y <= top), None)


def draw_choice(rooms, selected):
    draw_rectangle(180, 125, 780, 510, 26, 22, 24, filled=True)
    draw_rectangle(180, 125, 780, 510, 168, 127, 81)
    text_centered(480, 472, '점검을 부탁할 카메라', 25, (255, 220, 158))
    for index, (name, (left, bottom, right, top)) in enumerate(buttons(rooms)):
        chosen = index == selected
        draw_rectangle(left, bottom, right, top,
                       *(95, 70, 43) if chosen else (42, 35, 34), filled=True)
        draw_rectangle(left, bottom, right, top, *(224, 181, 106) if chosen else (113, 88, 64))
        label = '나중에 부탁한다' if name == 'cancel' else ROOMS[name].label
        text_centered((left + right) / 2, (bottom + top) / 2, label, 20)
    text_centered(480, 228, '클릭 / ↑↓ 선택 · Enter 요청 · Esc 취소', 15, (209, 194, 176))
