import textwrap

from pico2d import clear_canvas, update_canvas, get_events, draw_rectangle, SDL_QUIT, SDL_KEYDOWN
from sdl2 import SDLK_ESCAPE, SDLK_r, SDLK_LEFT, SDLK_RIGHT
from ui import text, text_centered
import game_framework
from run_history import duration_text
import game_settings
from record_ui import draw_records

SUSPICION_FAILURE = '이 정도로 의심을 쌓았다면 사건이 일어나지 않았을 겁니다.'

victory = False
withdrawal_ending = False
reason = ''
run_summary = None
reconstruction = None
show_evidence = False
evidence_page = 0
record_settings = None


def configure(won, why, *, abandoned=False, summary=None, report=None, record_context=None):
    global victory, reason, withdrawal_ending, run_summary, reconstruction, show_evidence, evidence_page
    global record_settings
    record_settings = record_context or (game_settings.difficulty, game_settings.preparation_seconds)
    victory, reason, withdrawal_ending = bool(won), why, abandoned
    run_summary = None if abandoned else summary
    reconstruction = report if won and not abandoned else None
    show_evidence, evidence_page = False, 0


def init(): pass

def finish(): pass

def update(): pass


def handle_events():
    global show_evidence, evidence_page
    for event in get_events():
        if event.type == SDL_QUIT or (event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE):
            game_framework.quit_game()
        elif event.type == SDL_KEYDOWN and event.key == SDLK_r:
            import play_mode
            game_framework.change_mode(play_mode)
            return
        elif event.type == SDL_KEYDOWN and event.key == ord('t'):
            from run_history import history
            import title_mode
            history.reset()
            game_framework.change_mode(title_mode)
            return
        elif event.type == SDL_KEYDOWN and victory and reconstruction is not None:
            if event.key == ord('n'):
                show_evidence = not show_evidence
            elif show_evidence and event.key in (SDLK_LEFT, SDLK_RIGHT):
                pages = max(1, (len(reconstruction.steps) + 2) // 3)
                evidence_page = (evidence_page + (1 if event.key == SDLK_RIGHT else -1)) % pages


def draw_attempt_summary(framed=True):
    if withdrawal_ending or run_summary is None:
        return
    if framed:
        draw_rectangle(90, 145, 870, 230, 29, 27, 27, filled=True)
    if run_summary.won:
        if reconstruction is not None and not reconstruction.complete:
            label = f'{run_summary.attempt}번의 시도 끝에 탈출 경로를 재현했습니다.'
        else:
            label = f'{run_summary.attempt}번의 시도 끝에 진실을 밝혔습니다.'
    else:
        label = f'이번 사건 게임 오버 {run_summary.failures}회 · 다음은 {run_summary.failures + 1}번째 도전'
    text(110, 205, label, 20, (255, 224, 171))
    text(110, 170, f'이번 도전 {duration_text(run_summary.seconds)} · 누적 플레이 {duration_text(run_summary.total_seconds)}', 18, (211, 207, 192))


def draw():
    clear_canvas()
    if withdrawal_ending:
        draw_rectangle(0, 0, 959, 639, 0, 0, 0, filled=True)
        text(90, 410, '윤시현 (탐정)', 23, (255, 220, 158))
        for index, line in enumerate(textwrap.wrap(reason, width=35)):
            text(90, 350 - index * 36, line, 25, (241, 238, 232))
        text_centered(480, 80, '[R] 다시 시도    [T] 타이틀    [Esc] 종료', 18, (165, 162, 158))
        update_canvas()
        return

    draw_rectangle(0, 0, 959, 639, 12, 11, 13, 255, filled=True)
    draw_records(90, 595, *(record_settings or
                          (game_settings.difficulty, game_settings.preparation_seconds)))
    title = '사건 재현 성공' if victory else '사건 재현 실패'
    if victory and reconstruction is not None and not reconstruction.complete:
        title = '탈출 재현 성공'
    color = (130, 230, 168) if victory else (244, 137, 145)
    text(310, 480, title, 36, color)
    if reconstruction is not None:
        text(90, 440, reconstruction.label, 17, (226, 203, 162))
        if show_evidence:
            draw_reconstruction()
            update_canvas()
            return
    text(90, 405, '윤시현 (탐정)', 23, (255, 220, 158))
    speech = reason if victory or reason == SUSPICION_FAILURE else reason + ' 이 재현을 다시 검토해 봐야겠군요.'
    for index, line in enumerate(textwrap.wrap(speech, width=38)):
        text(90, 350 - index * 34, line, 22)
    draw_attempt_summary()
    if reconstruction is not None:
        text(90, 111, '[N] 조사 기록과 실행한 행동 대조', 17, (226, 203, 162))
    text_centered(480, 70 if reconstruction is not None else 100, '[R] 다시 시도    [T] 타이틀    [Esc] 종료', 23)
    update_canvas()


def draw_reconstruction():
    pages = max(1, (len(reconstruction.steps) + 2) // 3)
    start = evidence_page * 3
    for offset, (label, verified, detail) in enumerate(reconstruction.steps[start:start + 3]):
        y = 395 - offset * 100
        color = (130, 230, 168) if verified else (244, 187, 130)
        text(90, y, ('확인 · ' if verified else '미확인 · ') + label, 20, color)
        for line, speech in enumerate(textwrap.wrap(detail, width=40)):
            text(90, y - 29 - line * 25, speech, 18)
    text(90, 100, f'{evidence_page + 1} / {pages}   ← → 기록 넘기기   [N] 엔딩으로', 17)
    text_centered(480, 60, '[R] 다시 시도    [T] 타이틀    [Esc] 종료', 23)
