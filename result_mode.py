import textwrap

from pico2d import clear_canvas, update_canvas, get_events, draw_rectangle, SDL_QUIT, SDL_KEYDOWN
from sdl2 import SDLK_ESCAPE, SDLK_r
from ui import text
import game_framework
from run_history import duration_text

SUSPICION_FAILURE = '이 정도로 의심을 쌓았다면 사건이 일어나지 않았을 겁니다.'

victory = False
withdrawal_ending = False
reason = ''
run_summary = None


def configure(won, why, *, abandoned=False, summary=None):
    global victory, reason, withdrawal_ending, run_summary
    victory, reason, withdrawal_ending = bool(won), why, abandoned
    run_summary = summary


def init(): pass

def finish(): pass

def update(): pass


def handle_events():
    for event in get_events():
        if event.type == SDL_QUIT or (event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE):
            game_framework.quit_game()
        elif event.type == SDL_KEYDOWN and event.key == SDLK_r:
            import play_mode
            game_framework.change_mode(play_mode)


def draw_attempt_summary(framed=True):
    if run_summary is None:
        return
    if framed:
        draw_rectangle(90, 145, 870, 230, 29, 27, 27, filled=True)
    if run_summary.won:
        label = f'게임오버 {run_summary.failures}회 후, {run_summary.attempt}번째 도전에서 성공'
    else:
        label = f'누적 게임오버 {run_summary.failures}회 · 다음은 {run_summary.failures + 1}번째 도전'
    text(110, 205, label, 20, (255, 224, 171))
    text(110, 170, f'이번 도전 {duration_text(run_summary.seconds)} · 누적 플레이 {duration_text(run_summary.total_seconds)}', 18, (211, 207, 192))
    if not run_summary.saved:
        text(110, 130, '기록 파일을 저장하지 못했습니다. 이번 실행 중에는 횟수가 유지됩니다.', 14, (244, 137, 145))


def draw():
    clear_canvas()
    if withdrawal_ending:
        draw_rectangle(0, 0, 959, 639, 0, 0, 0, filled=True)
        text(90, 410, '윤시현 (탐정)', 23, (255, 220, 158))
        for index, line in enumerate(textwrap.wrap(reason, width=35)):
            text(90, 350 - index * 36, line, 25, (241, 238, 232))
        draw_attempt_summary(framed=False)
        text(340, 80, '[R] 다시 시도    [Esc] 종료', 18, (165, 162, 158))
        update_canvas()
        return

    draw_rectangle(0, 0, 959, 639, 12, 11, 13, 255, filled=True)
    title = '사건 재현 성공' if victory else '사건 재현 실패'
    color = (130, 230, 168) if victory else (244, 137, 145)
    text(310, 480, title, 36, color)
    text(90, 405, '윤시현 (탐정)', 23, (255, 220, 158))
    speech = reason if victory or reason == SUSPICION_FAILURE else reason + ' 이 재현을 다시 검토해 봐야겠군요.'
    for index, line in enumerate(textwrap.wrap(speech, width=38)):
        text(90, 350 - index * 34, line, 22)
    draw_attempt_summary()
    text(302, 100, '[R] 다시 시도    [Esc] 종료', 23)
    update_canvas()
