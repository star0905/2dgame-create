"""Render the supplied mansion tileset, with shared furniture footprints.

The source sheet stays unchanged. Its grey sprite-sheet backing is removed
only when preparing cached game textures, never from the room floor tiles.
"""
from collections import deque
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image
from sprite import ASSETS, image_for

SHEET = ASSETS / 'mansion_tileset.png'
_textures = TemporaryDirectory(prefix='crimegame-mansion-')
SPRITES = {
    'bookcase': (1126, 498, 1210, 598),
    'cupboard': (652, 659, 725, 734),
    'console_desk': (550, 675, 644, 735),
    'sink': (550, 506, 642, 578),
    'stove': (641, 500, 688, 578),
    'prep_counter': (688, 502, 781, 578),
    'window': (985, 314, 1030, 390),
}


@lru_cache(None)
def furniture_image(name):
    """Flood only connected neutral sheet backing; keep dark sprite details."""
    with Image.open(SHEET) as sheet:
        image = sheet.convert('RGBA').crop(SPRITES[name])
    pixels = image.load()
    width, height = image.size
    pending = deque([(x, 0) for x in range(width)] +
                    [(x, height - 1) for x in range(width)] +
                    [(0, y) for y in range(height)] +
                    [(width - 1, y) for y in range(height)])
    visited = set()
    while pending:
        x, y = pending.popleft()
        if (x, y) in visited:
            continue
        visited.add((x, y))
        r, g, b, alpha = pixels[x, y]
        if max(r, g, b) - min(r, g, b) > 8 or not 35 <= r <= 105:
            continue
        pixels[x, y] = (r, g, b, 0)
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < width and 0 <= ny < height:
                pending.append((nx, ny))
    path = Path(_textures.name) / (name + '.png')
    image.save(path)
    return image_for(path)


def tile(room, source, area, step=64):
    """Tile clean wall/floor swatches in source-map coordinates."""
    left, top, right, bottom = area
    sx, sy, sw, sh = source
    sheet = image_for(SHEET)
    for y in range(top, bottom, step):
        for x in range(left, right, step):
            w, h = min(step, right - x), min(step, bottom - y)
            cx, cy = room.point(x + w / 2, y + h / 2)
            sample_w = max(1, round(sw * w / step))
            sample_h = max(1, round(sh * h / step))
            sheet.clip_draw(sx, 768 - sy - sample_h, sample_w, sample_h, cx, cy,
                            w * room.scale + .5, h * room.scale + .5)


def panel(room, source, area):
    sx, sy, sw, sh = source
    left, bottom, right, top = room.rect(area)
    image_for(SHEET).clip_draw(sx, 768 - sy - sh, sw, sh,
                              (left + right) / 2, (top + bottom) / 2,
                              right - left, top - bottom)


def furniture(room, name, footprint, rise=35):
    """Anchor the sprite's base to the collision rectangle's lower edge."""
    left, top, right, bottom = footprint[:4]
    x, y = room.point((left + right) / 2, bottom)
    w = (right - left) * room.scale
    h = (bottom - top + rise) * room.scale
    furniture_image(name).draw(x, y + h / 2, w, h)


WOOD_FLOOR = (24, 135, 114, 114)
WALL = (252, 22, 132, 110)
WOOD_TRIM = (24, 110, 220, 22)


def draw_extension(room, name):
    # One consistent wall course and parquet replace stretched stone strips.
    tile(room, WOOD_FLOOR, (20, 90, 780, 400), step=80)
    tile(room, WALL, (0, 0, 800, 90), step=100)
    panel(room, WOOD_TRIM, (0, 83, 800, 94))
    panel(room, WOOD_TRIM, (0, 400, 800, 412))
    panel(room, WOOD_TRIM, (0, 90, 20, 412))
    panel(room, WOOD_TRIM, (780, 90, 800, 412))
    # The passages themselves show where to walk, with no open-door overlays.
    for door in room.doors:
        x, y = door.point
        if door.direction[0]:
            area = (0 if door.direction[0] < 0 else 780, y - door.span,
                    20 if door.direction[0] < 0 else 800, y + door.span)
        elif door.direction[1] > 0:
            area = (x - door.span, 0, x + door.span, 94)
        else:
            area = (x - door.span, 400, x + door.span, 420)
        tile(room, WOOD_FLOOR, area)
    if name == 'security_lobby':
        panel(room, (780, 135, 180, 138), (300, 145, 500, 350))
    elif name == 'security_room':
        panel(room, (780, 135, 180, 138), (325, 210, 475, 320))
    # No new collision objects: these sprites use the existing footprints.
    for i, box in enumerate(room.furniture):
        if name == 'service':
            left, top, right, bottom = box[:4]
            middle = (top + bottom) / 2
            furniture(room, 'bookcase', (left, top, right, middle), rise=12)
            furniture(room, 'bookcase', (left, middle, right, bottom), rise=12)
        elif name == 'security_room' and i < 2:
            furniture(room, 'console_desk', box, rise=10)
        else:
            furniture(room, 'cupboard', box, rise=20)
    # Windows live entirely above the walkable floor.
    for x in ((115, 685) if name != 'service' else (110, 690)):
        px, py = room.point(x, 83)
        furniture_image('window').draw(px, py + 34 * room.scale,
                                        35 * room.scale, 68 * room.scale)
    if name == 'security_room':
        # A monitor uses the provided foyer terminal, including its wood frame.
        screen = image_for(ASSETS / 'rooms' / 'foyer.png')
        for x in (185, 255, 535, 605):
            px, py = room.point(x, 92)
            screen.clip_draw(85, 438 - 365, 43, 32, px, py,
                              43 * room.scale, 32 * room.scale)


def work_passage(room, door):
    """A newly found lateral passage cuts the wall instead of floating over it."""
    x, y = door.point
    if not door.direction[0]:
        tile(room, (988, 135, 136, 136),
             (x - door.span, room.crop[1], x + door.span, y + 4), step=136)
    else:
        tile(room, WOOD_FLOOR, (x - 14, y - door.span, x + 14, y + door.span))


def draw_kitchen(room):
    """Keep the kitchen art upright while turning its counter arrangement left."""
    left, top, right, bottom = room.floor
    tile(room, (988, 135, 136, 136), (left, top, right, bottom), step=136)
    tile(room, (24, 22, 220, 110), (1088, 59, 1512, top), step=106)
    panel(room, WOOD_TRIM, (1088, top - 10, 1512, top))
    panel(room, WOOD_TRIM, (1088, top, left, 475))
    panel(room, WOOD_TRIM, (right, top, 1512, 475))
    panel(room, WOOD_TRIM, (left, bottom, right, 475))
    banquet = next(d for d in room.doors if d.target == 'banquet')
    tile(room, (988, 135, 136, 136),
         (right, banquet.point[1] - banquet.span, 1512, banquet.point[1] + banquet.span), step=136)
    for sprite, box in zip(('sink', 'stove', 'prep_counter'), room.furniture[:3]):
        furniture(room, sprite, box, rise=25)
    # Reuse the original kitchen island and crates, anchored to their unchanged feet.
    image = image_for(ASSETS / 'rooms' / 'kitchen.png')
    for source, area in (
            ((130, 237, 108, 73), (1218, 283, 1326, 356)),
            ((23, 350, 51, 55), (1110, 402, 1161, 457)),
            ((74, 377, 30, 27), (1162, 433, 1192, 460)),
            ((104, 374, 50, 30), (1194, 430, 1244, 460))):
        sx, sy, sw, sh = source
        x0, y0, x1, y1 = room.rect(area)
        image.clip_draw(sx, 426 - sy - sh, sw, sh, (x0 + x1) / 2, (y0 + y1) / 2,
                        x1 - x0, y1 - y0)


def draw_banquet_prep(room):
    """A dedicated serving cabinet keeps the route memo off the candle stand."""
    image = image_for(ASSETS / 'rooms' / 'banquet.png')
    for y in range(383, 467, 40):
        for x in range(469, 564, 40):
            w, h = min(40, 564 - x), min(40, 467 - y)
            cx, cy = room.point(x + w / 2, y + h / 2)
            image.clip_draw(31, 201, w, h, cx, cy, w * room.scale + .5, h * room.scale + .5)
    furniture(room, 'console_desk', (470, 412, 560, 462), rise=15)
