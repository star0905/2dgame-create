"""Visible phase marker, not the vault alarm or an NPC alert trigger."""
from contextlib import contextmanager
from math import cos, pi, sqrt
import pico2d
from pico2d import draw_rectangle
from rooms import VIEW_Y
from ui import text
from music import music


@contextmanager
def alpha_blending():
    # pico2d rectangles need explicit SDL blending for translucent warning edges.
    renderer = getattr(getattr(pico2d, 'open_canvas', None), '__globals__', {}).get('renderer')
    if renderer:
        from ctypes import c_int, byref
        from sdl2 import SDL_GetRenderDrawBlendMode, SDL_SetRenderDrawBlendMode, SDL_BLENDMODE_BLEND
        previous = c_int()
        SDL_GetRenderDrawBlendMode(renderer, byref(previous))
        SDL_SetRenderDrawBlendMode(renderer, SDL_BLENDMODE_BLEND)
    try:
        yield
    finally:
        if renderer:
            SDL_SetRenderDrawBlendMode(renderer, previous.value)


def disc(x, y, radius, color):
    for dy in range(-radius, radius + 1):
        half = int(sqrt(radius * radius - dy * dy))
        draw_rectangle(x - half, y + dy, x + half, y + dy, *color, filled=True)


class PhaseFeedback:
    def __init__(self, stage):
        self.ended = not stage.can_prepare
        self.elapsed = 0.0
        self.banner_remaining = 0.0
        music.select('urgent' if self.ended else 'calm', immediate=True)

    def sync(self, stage):
        ended = not stage.can_prepare
        if ended != self.ended:
            self.ended = ended
            self.elapsed = 0.0
            self.banner_remaining = 4.0 if ended else 0.0
            music.select('urgent' if ended else 'calm')

    def update(self, dt, stage):
        self.sync(stage)
        self.elapsed += max(0, dt)
        self.banner_remaining = max(0.0, self.banner_remaining - max(0, dt))
        music.update(dt)

    def draw(self, room):
        width, height = room.size
        left, right = int(480 - width / 2), int(480 + width / 2)
        bottom, top = max(94, int(VIEW_Y - height / 2)), min(580, int(VIEW_Y + height / 2))
        pulse = .5 - .5 * cos(self.elapsed * 2 * pi / 1.8)
        with alpha_blending():
            if self.ended:
                draw_rectangle(left, bottom, right, top, 145, 8, 17, 12, filled=True)
                opacity = int(58 + 45 * pulse)
                for box in ((left, bottom, left + 7, top), (right - 7, bottom, right, top),
                            (left, top - 5, right, top), (left, bottom, right, bottom + 5)):
                    draw_rectangle(*box, 216, 35, 42, opacity, filled=True)
            lamp_y = min(555, top - 24)
            for x in (left + 23, right - 23):
                draw_rectangle(x - 12, lamp_y - 14, x + 12, lamp_y + 14, 36, 31, 29, filled=True)
                if self.ended:
                    disc(x, lamp_y, 17, (236, 48, 43, int(22 + 18 * pulse)))
                    disc(x, lamp_y, 9, (int(191 + 48 * pulse), 42, 38))
                    disc(x - 2, lamp_y + 3, 3, (255, 174, 143))
                else:
                    disc(x, lamp_y, 9, (65, 54, 48))
                    disc(x - 2, lamp_y + 3, 3, (108, 87, 65))
            if self.banner_remaining > 0:
                draw_rectangle(290, 497, 670, 555, 55, 12, 19, 225, filled=True)
                text(407, 532, '준비 종료', 27, (255, 217, 193))
                text(326, 509, '이제 남은 준비 상태로 행동해야 합니다.', 17, (255, 235, 216))
