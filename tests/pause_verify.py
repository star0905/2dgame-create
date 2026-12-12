"""Pause is reversible; a fresh case resets play state without erasing lifetime records."""
from pathlib import Path
from types import SimpleNamespace
support = Path(__file__).with_name('headless_verify.py')
exec(compile(support.read_text(encoding='utf-8').split('from sprite import SpriteAnimator')[0],
             str(support), 'exec'), {'__file__': str(support)})
import pico2d as lib
import sdl2 as sdl
import play_mode as pm, game_framework as gf, game_settings as settings
import intro_mode, title_mode, result_mode
from run_history import history
from pause_menu import buttons
from music import music
from ui import text_width


def key(value):
    mode = gf.current_mode
    mode.get_events = lambda: [SimpleNamespace(type=lib.SDL_KEYDOWN, key=value)]
    mode.handle_events()


def click(action):
    left, bottom, right, top = dict(buttons())[action]
    pm.get_events = lambda: [SimpleNamespace(type=sdl.SDL_MOUSEBUTTONDOWN,
        button=sdl.SDL_BUTTON_LEFT, x=(left+right)/2, y=639-(bottom+top)/2)]
    pm.handle_events()


def start():
    history.reset();settings.select_difficulty('hard');settings.preparation_seconds = 75
    gf.change_mode(pm);pm.dialogue.pages = [];gf.running = True


def lifetime():
    return pm.records.game_overs, pm.records.reconstructions, dict(pm.records.best_times)


def snapshot():
    return (pm.player.x, pm.player.y, pm.stage.preparation_remaining, pm.stage.suspicion,
            pm.stage.invulnerability_timer, pm.stage.capture_grace,
            pm.stage.photographer_remaining, pm.surveillance.disabled_remaining,
            history.seconds, history.failures, history.total_seconds,
            tuple((n.room, n.x, n.y, n.brain.investigation.memory_remaining) for n in pm.npcs),
            tuple(c.time for c in pm.surveillance.cameras), pm.pursuit.delay)


start()
pm.player.keys.add(sdl.SDLK_w)
pm.stage.photographer_remaining = 22;pm.surveillance.disabled_remaining = 11
pm.stage.jewel_taken = pm.stage.jewel_witnessed = True
pm.stage.capture_grace = .8
pm.pursuit._add(pm.npcs[2]);pm.pursuit.crossing_grace[pm.npcs[2]] = .6
history.update(5)
before = snapshot();case = history.case
key(sdl.SDLK_ESCAPE)
assert pm.pause_menu.active and not pm.player.keys and gf.running
gf.frame_time = 10;pm.update()
assert before == snapshot() and history.case is case
pm.draw()
key(sdl.SDLK_ESCAPE)
assert not pm.pause_menu.active and not pm.player.keys and before == snapshot()
key(sdl.SDLK_ESCAPE);click('continue')
assert not pm.pause_menu.active

# The dialogue retains its exact page beneath the pause overlay.
pm._speak((('speaker', 'first'), ('speaker', 'second')))
pm.dialogue.advance();page = pm.dialogue.index
key(sdl.SDLK_ESCAPE);assert pm.pause_menu.active
gf.frame_time = 10;pm.update();pm.draw()
key(sdl.SDLK_ESCAPE)
assert pm.dialogue.active and pm.dialogue.index == page
pm.dialogue.pages = []

# Existing modal Escape actions keep their original close/cancel behavior.
pm.input_code_mode = True;key(sdl.SDLK_ESCAPE)
assert not pm.input_code_mode and not pm.pause_menu.active
pm.investigation.notebook = True;key(sdl.SDLK_ESCAPE)
assert not pm.investigation.notebook and not pm.pause_menu.active
pm.investigation.active = True;key(sdl.SDLK_ESCAPE)
assert not pm.investigation.active and not pm.pause_menu.active
pm.camera_choices = ('hall',);key(sdl.SDLK_ESCAPE)
assert not pm.camera_choices and not pm.pause_menu.active

# A new-case action discards every transient state, including the current case series.
pm.player.held_item = 'knife'
pm.stage.security_disabled = pm.stage.athlete_unavailable = True
pm.stage.service_key_obtained = pm.stage.service_discovered = True
pm.npcs[1].sleeping = True;pm.npcs[1].visible = False
pm.investigation.charges = 2
pm.investigation.files[0].visible = False
pm.investigation.notes['foyer'] = ('note', ('line',))
pm.stage.observed_cameras.add('hall')
history.failures = 2;history.total_seconds = 45
old_code = history.case.code;persisted = lifetime()
key(sdl.SDLK_ESCAPE);click('restart')
assert gf.current_mode is intro_mode and intro_mode.page == 0
assert history.case is None and history.previous_code == old_code
assert not history.active and history.failures == history.seconds == history.total_seconds == 0
assert lifetime() == persisted and music.target == 'calm'
while gf.current_mode is intro_mode:key(sdl.SDLK_RETURN)
assert gf.current_mode is pm and history.case.code != old_code
assert settings.difficulty == 'hard' and pm.stage.preparation_remaining == 75
assert pm.player.held_item is None and pm.stage.current_room == 'foyer'
assert not pm.stage.security_disabled and not pm.stage.athlete_unavailable
assert not pm.stage.service_key_obtained and not pm.stage.service_discovered
assert not pm.stage.jewel_taken and not pm.stage.jewel_witnessed and not pm.pursuit.active
assert pm.npcs[1].visible and not pm.npcs[1].sleeping
assert not pm.investigation.notes and not pm.investigation.records
assert pm.investigation.charges == 0 and all(x.visible for x in pm.investigation.files)
assert not pm.stage.observed_cameras and not pm.pause_menu.active
assert lifetime() == persisted

# Failure retry keeps the case and count, unlike the explicit new-case action.
pm.dialogue.pages = [];same_case = history.case
pm._end(False, result_mode.SUSPICION_FAILURE)
assert history.failures == 1
key(sdl.SDLK_r)
assert gf.current_mode is pm and history.case is same_case and history.failures == 1
pm.dialogue.pages = []
key(sdl.SDLK_ESCAPE);key(sdl.SDLK_DOWN);key(sdl.SDLK_DOWN);key(sdl.SDLK_RETURN)
assert gf.current_mode is title_mode and history.case is None and history.failures == 0
assert settings.difficulty == 'hard' and settings.preparation_seconds == 75

# Result-screen T also returns to settings and clears only the in-session series.
gf.change_mode(pm);pm.dialogue.pages = []
pm._end(False, result_mode.SUSPICION_FAILURE);saved = lifetime()
key(ord('t'))
assert gf.current_mode is title_mode and history.failures == 0 and lifetime() == saved

gf.change_mode(pm);pm.dialogue.pages = []
key(sdl.SDLK_ESCAPE);click('quit')
assert not gf.running and lifetime() == saved
assert text_width('현장·수첩·암호·이번 사건 시도 횟수가 초기화됩니다.', 16) < 600
assert all(len(page) <= 3 for page in intro_mode.DIALOGUE)
print('PASS: pause/resume/input clearing, frozen timers and NPCs, dialogue/modal precedence, complete fresh-case reset, lifetime preservation, R retry versus new case, title/quit and both input methods')
