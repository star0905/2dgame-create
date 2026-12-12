"""타이틀과 첫 플레이 사이에 나오는 탐정 윤시현의 사건 브리핑."""

import game_framework
import textwrap
from dialogue import scene
from music import music
from pico2d import (
    SDL_KEYDOWN, SDL_QUIT, clear_canvas, draw_rectangle, get_events, update_canvas,
)
from rooms import SCREEN_H, SCREEN_W
from sdl2 import SDLK_ESCAPE, SDLK_RETURN, SDLK_SPACE
from sprite import ASSETS, SpriteAnimator, image_for
from ui import text


# Keep the briefing editable beside the other dialogue scripts.
DIALOGUE = tuple(tuple(textwrap.wrap(speech, width=37)) for _, speech in scene('INTRO'))


def init():
    global page, detective, background
    page = 0
    music.select('calm', immediate=True)
    detective = SpriteAnimator('detective')
    background = image_for(ASSETS / 'rooms' / 'foyer.png')


def finish():
    pass


def update():
    music.update(game_framework.frame_time)


def handle_events():
    global page
    for event in get_events():
        if event.type == SDL_QUIT:
            game_framework.quit_game()
            return
        if event.type != SDL_KEYDOWN:
            continue
        if music.handle_key(event.key):
            continue
        if event.key == SDLK_ESCAPE:
            import title_mode

            game_framework.change_mode(title_mode)
            return
        if event.key in (SDLK_RETURN, SDLK_SPACE):
            if page + 1 < len(DIALOGUE):
                page += 1
            else:
                import play_mode

                game_framework.change_mode(play_mode)
            return


def draw():
    clear_canvas()
    draw_rectangle(0, 0, SCREEN_W - 1, SCREEN_H - 1, 12, 11, 13, filled=True)
    background.draw(480, 406, 790, 478)
    detective.draw(480, 300, 126, 180)

    draw_rectangle(36, 30, 924, 263, 31, 24, 24, filled=True)
    draw_rectangle(36, 30, 924, 263, 155, 112, 72)
    text(63, 239, '탐정 윤시현', 26, (255, 218, 151))
    for index, line in enumerate(DIALOGUE[page]):
        text(64, 185 - index * 35, line, 22, (255, 247, 227))

    action = '재현 시작' if page == len(DIALOGUE) - 1 else '다음'
    text(64, 62, f'Enter / Space  {action}      Esc  타이틀로', 16, (225, 207, 187))
    update_canvas()
