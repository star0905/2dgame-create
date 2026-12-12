"""Camera choices expose encountered destinations and only dispatch on confirmation."""
from pathlib import Path
from types import SimpleNamespace
support = Path(__file__).with_name('headless_verify.py')
exec(compile(support.read_text(encoding='utf-8').split('from sprite import SpriteAnimator')[0],
             str(support), 'exec'), {'__file__': str(support)})
import play_mode as pm
import game_framework as gf
import game_settings
import sdl2 as sdl
import pico2d as lib
from camera_choice import buttons, button_at


def key(k):
    pm.get_events = lambda: [SimpleNamespace(type=lib.SDL_KEYDOWN, key=k)]
    pm.handle_events()


def click(name):
    box = dict(buttons(pm.camera_choices))[name]
    x, y = (box[0]+box[2])/2, (box[1]+box[3])/2
    assert button_at(x, y, pm.camera_choices) == name
    pm.get_events = lambda: [SimpleNamespace(type=sdl.SDL_MOUSEBUTTONDOWN,
        button=sdl.SDL_BUTTON_LEFT, x=x, y=639-y)]
    pm.handle_events()


def begin(observed, mode='normal'):
    game_settings.select_difficulty(mode)
    gf.change_mode(pm);pm.dialogue.pages = []
    pm.stage.photographer_introduced = True
    pm.stage.observed_cameras.update(observed)
    photo = pm.npcs[4]
    pm.stage.current_room = photo.room
    pm.player.x, pm.player.y = photo.x, photo.y
    pm._interact_npc(photo)
    return photo


for mode in ('normal', 'hard'):
    photo = begin(('hall', 'security_lobby', 'service'), mode)
    assert pm.camera_choices == ('hall', 'security_lobby', 'service')
    assert not pm.stage.photographer_busy
    before = (pm.stage.preparation_remaining, pm.surveillance.cameras[0].time,
              pm.history.seconds, [(n.x, n.y) for n in pm.npcs])
    gf.frame_time = 2;pm.update()
    assert before == (pm.stage.preparation_remaining, pm.surveillance.cameras[0].time,
                      pm.history.seconds, [(n.x, n.y) for n in pm.npcs])
    # Select the third camera, despite the hallway having been seen first.
    start = photo.room, photo.x, photo.y
    key(sdl.SDLK_DOWN);key(sdl.SDLK_DOWN);key(sdl.SDLK_RETURN)
    assert not pm.camera_choices and pm.stage.photographer_busy
    assert pm.stage.photographer_remaining == 45
    assert photo.patrol == [('service', (650, 210), 45.0)]
    assert start == (photo.room, photo.x, photo.y)
    assert '사용인 복도' in ' '.join(' '.join(lines) for _, lines in pm.dialogue.pages)
    pm.dialogue.pages = [];pm.stage.photographer_remaining = 20
    pm._interact_npc(photo)
    assert not pm.camera_choices and pm.stage.photographer_remaining == 20

for destination in ('hall', 'security_lobby', 'service'):
    photo = begin((destination,))
    assert pm.camera_choices == (destination,)
    click(destination)
    assert photo.patrol[0][0] == destination and pm.stage.photographer_busy

photo = begin(('hall',))
gf.running = True;key(sdl.SDLK_ESCAPE)
assert gf.running and not pm.camera_choices and not pm.stage.photographer_busy
pm._interact_npc(photo);click('cancel')
assert not pm.stage.photographer_busy and not pm.camera_choices
# Selecting an unseen destination cannot create a patrol or consume the timer.
pm._interact_npc(photo);pm._choose_camera('service')
assert not pm.stage.photographer_busy and pm.stage.photographer_remaining == 0
gf.change_mode(pm)
assert not pm.camera_choices and pm.camera_choice_index == 0
print('PASS: observed-only camera destinations, all mouse targets, keyboard selection, cancellation, pause, request dialogue, busy timer and retry reset')
