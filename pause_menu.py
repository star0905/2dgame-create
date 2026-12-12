"""Paused-world controls; starting a new case is distinct from retrying a failure."""
from pico2d import draw_rectangle, SDL_KEYDOWN
from sdl2 import (SDLK_ESCAPE, SDLK_RETURN, SDLK_SPACE, SDLK_UP, SDLK_DOWN,
                  SDL_MOUSEBUTTONDOWN, SDL_MOUSEMOTION, SDL_BUTTON_LEFT)
from rooms import SCREEN_H
from ui import text_centered

OPTIONS = (('continue', '계속하기'), ('restart', '새 사건으로 처음부터'),
           ('title', '타이틀로 돌아가기'), ('quit', '게임 종료'))


def buttons():
    return [(action, (255, 384 - row * 61, 705, 424 - row * 61))
            for row, (action, _) in enumerate(OPTIONS)]


class PauseMenu:
    def __init__(self):
        self.active = False
        self.selected = 0

    def open(self):
        self.active, self.selected = True, 0

    def close(self):
        self.active = False

    def handle_event(self, event):
        if event.type == SDL_KEYDOWN:
            if event.key == SDLK_ESCAPE:return 'continue'
            if event.key in (SDLK_UP, SDLK_DOWN):
                self.selected = (self.selected + (1 if event.key == SDLK_DOWN else -1)) % len(OPTIONS)
            elif event.key in (SDLK_RETURN, SDLK_SPACE):
                return OPTIONS[self.selected][0]
        elif event.type in (SDL_MOUSEBUTTONDOWN, SDL_MOUSEMOTION):
            x, y = event.x, SCREEN_H - 1 - event.y
            for row, (action, (left, bottom, right, top)) in enumerate(buttons()):
                if left <= x <= right and bottom <= y <= top:
                    self.selected = row
                    if event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT:
                        return action
        return None

    def draw(self):
        draw_rectangle(160, 115, 800, 525, 26, 22, 24, filled=True)
        draw_rectangle(160, 115, 800, 525, 168, 127, 81)
        text_centered(480, 485, '재현 일시정지', 28, (255, 220, 158))
        text_centered(480, 450, '↑↓ 선택 · Enter / 클릭 실행 · Esc 계속', 16)
        for row, ((_, label), (_, (left, bottom, right, top))) in enumerate(zip(OPTIONS, buttons())):
            chosen = self.selected == row
            draw_rectangle(left, bottom, right, top,
                           *((95, 70, 43) if chosen else (42, 35, 34)), filled=True)
            draw_rectangle(left, bottom, right, top,
                           *((224, 181, 106) if chosen else (113, 88, 64)))
            text_centered(480, (bottom + top) / 2, label, 21)
        if OPTIONS[self.selected][0] in ('restart', 'title'):
            text_centered(480, 163, '현장·수첩·암호·이번 사건 시도 횟수가 초기화됩니다.', 16, (255, 205, 158))
            text_centered(480, 137, '누적 성공·실패 기록과 최단 기록은 유지됩니다.', 15, (209, 194, 176))
