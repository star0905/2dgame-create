"""Spatial aftermath clues: observations first, reconstructed paths afterwards."""
from functools import lru_cache
from math import hypot
from rooms import ROOMS
from pursuit import path_to
from pico2d import draw_rectangle
from ui import text
from game_data import load_json

_CASE_DATA = load_json('case_content.json')
TRACES = {
    room: (entry['label'], tuple(entry['point']), tuple(entry['lines']))
    for room, entry in _CASE_DATA['traces'].items()
}
ROUTES = {
    room: tuple(tuple(point) for point in route)
    for room, route in _CASE_DATA['routes'].items()
}
DEDUCTIONS = tuple(
    (frozenset(entry['required_rooms']), entry['label'], tuple(entry['lines']))
    for entry in _CASE_DATA['deductions']
)


@lru_cache(None)
def reconstructed_path(room_name):
    start, end = ROUTES[room_name]
    room = ROOMS[room_name]
    a, b = room.point(*start), room.point(*end)
    return [a] + path_to(room_name, a, b)


def draw_footprints(room_name):
    route = reconstructed_path(room_name)
    spacing, remaining, count = 24.0, 0.0, 0
    for a, b in zip(route, route[1:]):
        length = hypot(b[0] - a[0], b[1] - a[1])
        if not length:
            continue
        while remaining <= length:
            t = remaining / length
            side = 4 if count % 2 else -4
            x = a[0] + (b[0] - a[0]) * t - (b[1] - a[1]) / length * side
            y = a[1] + (b[1] - a[1]) * t + (b[0] - a[0]) / length * side
            draw_rectangle(int(x - 2), int(y - 4), int(x + 2), int(y + 4), 168, 217, 231, filled=True)
            remaining += spacing
            count += 1
        remaining -= length


def draw_trace(room_name, revealed):
    label, point, _ = TRACES[room_name]
    x, y = ROOMS[room_name].point(*point)
    if revealed:
        draw_footprints(room_name)
    draw_rectangle(int(x - 9), int(y - 7), int(x - 3), int(y + 4), 170, 212, 229, filled=True)
    draw_rectangle(int(x + 2), int(y - 1), int(x + 8), int(y + 10), 170, 212, 229, filled=True)
    text(int(x - min(90, len(label)*6)), int(y + 29), label, 14, (192, 233, 245))
