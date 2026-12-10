"""No external window or pico2d needed. Run from project root."""
from pathlib import Path
import sys
from math import hypot
import types
import os
from tempfile import TemporaryDirectory
from PIL import Image

_record_storage = TemporaryDirectory(prefix='crimegame-test-records-')
os.environ['CRIMEGAME_RECORDS_PATH'] = str(Path(_record_storage.name) / 'records.json')

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))

# Minimal stubs for logic/render contract tests in CI/headless environments.
lib = types.ModuleType('pico2d')
class TestImage:
    def __init__(self, src):
        assert Path(src).is_file(), src
        self.src = src
        self.drawn = []
    def clip_draw(self, *args): self.drawn.append(('clip',args))
    def clip_composite_draw(self, *args): self.drawn.append(('composite',args))
    def draw(self,*args): self.drawn.append(('draw',args))
class TestFont:
    def draw(self, *args): pass
lib.load_image = TestImage
lib.load_font = lambda *args: TestFont()
lib.SDL_KEYDOWN = 1
lib.SDL_KEYUP = 2
lib.SDL_QUIT = 3
lib.open_canvas = lambda *args: None
lib.close_canvas = lambda *args: None
lib.clear_canvas = lambda *args: None
lib.update_canvas = lambda *args: None
lib.draw_rectangle = lambda *args, **kwargs: None
lib.get_events = lambda: []
lib.delay = lambda *args: None
sys.modules['pico2d'] = lib

sdl = types.ModuleType('sdl2')
for i,name in enumerate(['w','a','s','d','UP','DOWN','LEFT','RIGHT',
                         'ESCAPE','RETURN','SPACE','r','e','q','BACKSPACE'], start=11):
    setattr(sdl,'SDLK_'+name,i)
sdl.SDL_MOUSEBUTTONDOWN = 1001
sdl.SDL_MOUSEMOTION = 1002
sdl.SDL_BUTTON_LEFT = 1
sys.modules['sdl2'] = sdl

from sprite import SpriteAnimator
from stage import Stage
from player import Player
import play_mode
import title_mode
from rooms import ROOMS

character_files=list((BASE/'assets'/'characters').glob('*.png'))
assert len(character_files)==8, f'expected 8 chars, got {character_files}'
for fn in character_files:
    im=Image.open(fn)
    assert im.mode=='RGBA', fn
    assert im.size == (512, 512), (fn,im.size)
    assert im.getpixel((0,0))[3]==0, fn
    for row in range(4):
        for col in range(4):
            a=im.crop((128*col,128*row,128*(col+1),128*(row+1))).getchannel('A')
            assert a.getbbox() is not None, (fn, row, col)

spr=SpriteAnimator('culprit')
for direction,bottom in [('down',384),('up',256),('left',128),('right',0)]:
    spr.set_facing(direction)
    spr.update(0.2, True)
    spr.draw(20,30)
    _,args=spr.image.drawn[-1]
    assert args[1]==bottom, (direction,args)
assert spr.frame in range(4)
spr.update(0.01,False)
assert spr.frame==0

stage=Stage()
p=Player(stage)
x=p.x
p.keys.add(sdl.SDLK_d)
p.update(.1)
assert p.x>x and p.sprite.facing=='right'
p.keys.clear()
p.update(.1)
assert p.sprite.frame==0
p.held_item='knife'
hazard=stage.hazard_of(p)
assert hazard==('knife_outside_kitchen',2)
p.held_item='jewel'
assert stage.hazard_of(p)[1]==2
assert stage.robbery_outcome()[0] is True and not stage.safe_open
assert stage.safe_open_remaining == 6 and stage.alarm_active
assert stage.robbery_triggered
stage = Stage(athlete_unavailable=True, security_disabled=True, photographer_busy=True)
assert stage.robbery_outcome()[0]==True and stage.safe_open

title_mode.init()
title_mode.draw()
play_mode.init()
play_mode.dialogue.pages = []
assert len(play_mode.npcs)==6
assert play_mode.stage.current_room == 'foyer'
for name, room in ROOMS.items():
    for door in room.doors:
        if door.target != 'outside':
            other = ROOMS[door.target]
            play_mode.stage.current_room = door.target
            assert play_mode.stage.can_move(*other.point(*door.arrival)), (name, door)
            assert any(back.target == name for back in other.doors), (name, door)
play_mode.stage.current_room = 'foyer'
assert not play_mode.stage.can_move(*ROOMS['foyer'].point(155, 148))
play_mode.player.x, play_mode.player.y = ROOMS['foyer'].point(233, 174)
play_mode.player.keys.add(sdl.SDLK_w)
play_mode.update()
assert play_mode.stage.current_room == 'banquet'
assert play_mode._nearest_interactable() is None
play_mode.player.keys.clear()
play_mode.draw()

assert len(play_mode.items)==3
assert play_mode.player.character=='culprit'
# Ensure every actor and item has a readable sprite/image.
for o in play_mode.npcs + play_mode.items + play_mode.props + [play_mode.player]:
    o.draw()
# Changing direction and moving world objects also executes without exceptions.
for i in range(10):
    play_mode.player.keys.add(sdl.SDLK_w)
    play_mode.update()
play_mode.finish()
print('PASS: 8 RGBA sheets, 16 frames each, direction clipping, movement, interactions, stage branching, scene init/render')

# Empty carpet beside the study chair is reachable, while the chair and desk
# still block the player's feet.
study = ROOMS['study']
stage.current_room = 'study'
assert stage.can_move(*study.point(213, 733))
assert stage.can_move(*study.point(288, 733))
assert not stage.can_move(*study.point(250, 737))
assert not stage.can_move(*study.point(250, 786))

# Send E through the normal event handler, including competing targets.
from types import SimpleNamespace

play_mode.init()
play_mode.dialogue.pages = []
player = play_mode.player
coffee = play_mode.items[2]
play_mode.stage.current_room = coffee.room
player.x, player.y = coffee.x, coffee.y
player.sprite.set_facing('right')
assert play_mode._nearest_interactable() is coffee
assert '커피' in play_mode._interaction_hint(coffee)
press_e = SimpleNamespace(type=lib.SDL_KEYDOWN, key=sdl.SDLK_e)
play_mode.get_events = lambda: [press_e]
play_mode.handle_events()
assert player.held_item == 'coffee' and not coffee.visible

play_mode.stage.current_room = 'vault'
safe, alarm = play_mode.props[:2]
player.x, player.y = safe.x, safe.y - 60
player.sprite.set_facing('up')
assert play_mode._nearest_interactable() is safe
play_mode.handle_events()
assert play_mode.input_code_mode

play_mode.init()
play_mode.dialogue.pages = []
play_mode.stage.current_room = 'banquet'
npc = play_mode.npcs[0]
npc.room = 'banquet'  # Controlled fixture for facing-priority comparison.
coffee = play_mode.items[2]
play_mode.player.x, play_mode.player.y = 450, 375
npc.x, npc.y = 450, 318
coffee.x, coffee.y = 450, 435
coffee.interaction_surface = None  # This fixture moves the item off its furniture.
play_mode.player.sprite.set_facing('up')
assert play_mode._nearest_interactable() is coffee
play_mode.player.sprite.set_facing('down')
assert play_mode._nearest_interactable() is npc
play_mode.finish()
print('PASS: study furniture edges, E pickup, E safe input, facing preference')

# Starting in the foyer, holding Down reaches the exit without a jewel.
import game_framework
import result_mode

game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
play_mode.player.keys.add(sdl.SDLK_s)
for _ in range(60):
    if game_framework.current_mode is result_mode:
        break
    play_mode.update()
assert game_framework.current_mode is result_mode
assert result_mode.withdrawal_ending and not result_mode.victory
assert '이럴 용기' in result_mode.reason
result_mode.draw()

# Retry starts a fresh game, and exiting with a jewel still wins.
result_mode.get_events = lambda: [SimpleNamespace(type=lib.SDL_KEYDOWN, key=sdl.SDLK_r)]
result_mode.handle_events()
play_mode.dialogue.pages = []
assert game_framework.current_mode is play_mode and play_mode.stage.current_room == 'foyer'
assert play_mode.player.pickup('jewel')
play_mode.stage.jewel_taken = True
play_mode.player.keys.add(sdl.SDLK_s)
for _ in range(60):
    if game_framework.current_mode is result_mode:
        break
    play_mode.update()
assert game_framework.current_mode is result_mode
assert result_mode.victory and not result_mode.withdrawal_ending
print('PASS: withdrawal ending, retry, and jewel exit')

# Distinguish walkable floor near furniture from the solid footprints.
for room_name, walkable, solid in (
    ('banquet', ((765, 225), (615, 405)), ((765, 316), (765, 373))),
    ('vault', ((1402, 843), (1368, 740)), ((1402, 887), (1445, 882), (1406, 737))),
    ('kitchen', ((1180, 402), (1265, 293)), ((1178, 449), (1265, 337))),
    ('study', ((214, 735), (289, 735)), ((250, 737), (250, 788))),
    ('foyer', ((77, 196),), ((97, 176),)),
):
    stage.current_room = room_name
    for point in walkable:
        assert stage.can_move(*stage.room.point(*point)), (room_name, point)
    for point in solid:
        assert not stage.can_move(*stage.room.point(*point)), (room_name, point)

# The corridor rug is walkable, but its side wall still stops the player.
stage.current_room = 'hall'
assert stage.can_move(*stage.room.point(750, 780))
assert not stage.can_move(*stage.room.point(504, 850))
print('PASS: furniture footprints, open floor, and corridor wall')

# Cooldown ticks through the play loop and the same NPC can notice again.
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
play_mode.stage.current_room = 'vault'
guard = play_mode.npcs[2]
# A controlled observer in the restricted room tests the cooldown independently
# of the expert's production placement in the study.
guard.set_patrol([])
guard.move_to_room('vault', [(1174, 760)])
assert play_mode.stage.can_move(guard.x, guard.y)
play_mode.player.x, play_mode.player.y = guard.x, guard.y - 40
visible_to_guard = True
guard.can_see = lambda player: visible_to_guard
game_framework.frame_time = 0.5
play_mode.update()
assert play_mode.stage.suspicion == 1
for _ in range(4):
    play_mode.update()
assert play_mode.stage.suspicion == 1
play_mode.update()
assert play_mode.stage.suspicion == 2
visible_to_guard = False
for _ in range(5):
    play_mode.update()
assert play_mode.stage.suspicion == 2
visible_to_guard = True
play_mode.stage.security_disabled = True
play_mode.update()
assert play_mode.stage.suspicion == 2
assert play_mode.player.pickup('jewel')
play_mode.update()
assert game_framework.current_mode is play_mode
assert play_mode.stage.jewel_witnessed and guard in play_mode.pursuit.pursuers
assert play_mode.stage.suspicion == 2
print('PASS: repeated witnessing, breaking line of sight, alarm bypass and jewel eyewitness pursuit')

# Pick up case files while holding an ordinary item. Investigations spend
# a charge once per room, freeze the reconstruction, and preserve its state.
from investigation import EVIDENCE
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
case = play_mode.investigation
assert play_mode.player.pickup('knife')
packet = case.files[0]
play_mode.player.x, play_mode.player.y = packet.x, packet.y
def press(key):
    while play_mode.dialogue.active:
        play_mode.dialogue.advance()
    play_mode.get_events = lambda: [SimpleNamespace(type=lib.SDL_KEYDOWN, key=key)]
    play_mode.handle_events()
press(sdl.SDLK_e)
assert case.charges == 1 and not packet.visible
press(ord('h'))
assert case.active and case.charges == 0
press(ord('h'))
assert not case.active
case.charges = 1
play_mode.stage.current_room = 'banquet'
play_mode.player.x, play_mode.player.y = ROOMS['banquet'].point(765, 425)
press(ord('h'))
assert case.active and case.charges == 0
position = play_mode.player.x, play_mode.player.y
npc_positions = [(n.x, n.y) for n in play_mode.npcs]
play_mode.stage.invulnerability_timer = 1.5
play_mode.player.keys.add(sdl.SDLK_w)
play_mode.update()
assert (play_mode.player.x, play_mode.player.y) == position
assert [(n.x, n.y) for n in play_mode.npcs] == npc_positions
assert play_mode.stage.invulnerability_timer == 1.5
assert play_mode.player.held_item == 'knife'
case.x, case.y = ROOMS['banquet'].point(*EVIDENCE['banquet'][1])
press(sdl.SDLK_e)
assert 'banquet' in case.notes
play_mode.draw()
press(ord('n'))
assert case.notebook
play_mode.draw()
press(sdl.SDLK_ESCAPE)
assert case.active and not case.notebook
press(ord('h'))
assert not case.active
assert not play_mode.player.keys
press(ord('h'))
assert case.charges == 0
press(ord('h'))
# Unlock another room and inspect every evidence marker at reachable coordinates.
play_mode.stage.current_room = 'hall'
play_mode.player.x, play_mode.player.y = ROOMS['hall'].point(750, 800)
press(ord('h'))
assert case.charges == 0 and not case.active
play_mode.stage.current_room = 'vault'
press(ord('h'))
assert not case.active and case.charges == 0
for room_name, (_, point, _) in EVIDENCE.items():
    play_mode.stage.current_room = room_name
    assert play_mode.stage.can_move(*ROOMS[room_name].point(*point)), room_name
    case.x, case.y = ROOMS[room_name].point(*point)
    case.inspect(room_name)
assert set(case.notes) == set(ROOMS)
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
assert play_mode.investigation.charges == 0
assert not play_mode.investigation.notes
assert all(f.visible for f in play_mode.investigation.files)
print('PASS: files, consumption, frozen reconstruction, notebook, all evidence and reset')

# Every material placement can teach the first pickup, independently of charges.
for first_index in range(len(play_mode.investigation.files)):
    game_framework.change_mode(play_mode)
    play_mode.dialogue.pages = []
    case = play_mode.investigation
    assert not case.material_intro_seen
    actor = play_mode.player
    actor.pickup('knife')
    packet = case.files[first_index]
    play_mode.stage.current_room = packet.room
    actor.x, actor.y = packet.x, packet.y
    actor.keys.add(sdl.SDLK_w)
    press(sdl.SDLK_e)
    assert case.charges == 1 and not packet.visible
    assert case.material_intro_seen and play_mode.dialogue.active
    assert not actor.keys and actor.held_item == 'knife'
    pages = str(play_mode.dialogue.pages)
    assert '힌트' in pages and '[H]' in pages and '[E]' in pages
    before = (play_mode.stage.preparation_remaining, play_mode.history.seconds,
              [(n.x, n.y) for n in play_mode.npcs])
    play_mode.update()
    assert before == (play_mode.stage.preparation_remaining, play_mode.history.seconds,
                      [(n.x, n.y) for n in play_mode.npcs])
    # E advances the guide without collecting another charge.
    play_mode.handle_events()
    assert case.charges == 1
    while play_mode.dialogue.active:
        play_mode.dialogue.advance()
    case.open_scene(packet.room, actor)
    assert case.charges == 0
    case.close(actor)
    packet = case.files[(first_index + 1) % len(case.files)]
    play_mode.stage.current_room = packet.room
    actor.x, actor.y = packet.x, packet.y
    press(sdl.SDLK_e)
    assert case.charges == 1 and not packet.visible
    assert not play_mode.dialogue.active and case.material_intro_seen
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
assert not play_mode.investigation.material_intro_seen
print('PASS: first material guide in every room, dialogue pause, E advance, spent-charge non-repeat and retry reset')

# Combining works in either order and consumes each ingredient once.
for first_index, second_index in ((2, 1), (1, 2)):
    game_framework.change_mode(play_mode)
    play_mode.dialogue.pages = []
    actor = play_mode.player
    first, second = play_mode.items[first_index], play_mode.items[second_index]
    for ingredient in (first, second):
        play_mode.stage.current_room = ingredient.room
        actor.x, actor.y = ingredient.x, ingredient.y
        assert play_mode._nearest_interactable() is ingredient
        press(sdl.SDLK_e)
    assert actor.held_item == 'sleeping_coffee'
    assert not first.visible and not second.visible
    actor.draw()
    press(sdl.SDLK_q)
    dropped = play_mode.items[-1]
    assert actor.held_item is None and dropped.item_name == 'sleeping_coffee'
    dropped.draw()
    press(sdl.SDLK_e)
    assert actor.held_item == 'sleeping_coffee' and not dropped.visible
    guard = play_mode.npcs[1]
    play_mode.stage.current_room = guard.room
    actor.x, actor.y = guard.x, guard.y
    press(sdl.SDLK_e)
    assert guard.sleeping and not guard.visible and not guard.working
    assert play_mode.stage.athlete_unavailable and actor.held_item is None
    assert not guard.can_see(actor)
    guard.draw()
    actor.pickup('knife')
    press(sdl.SDLK_e)
    assert actor.held_item == 'knife'
    # Other preparations still gate the existing robbery outcome.
    play_mode.stage.security_disabled = True
    play_mode.stage.photographer_busy = True
    owner = play_mode.npcs[0]
    play_mode.stage.current_room = owner.room
    actor.x, actor.y = owner.x, owner.y
    press(sdl.SDLK_e)
    assert play_mode.stage.safe_open and play_mode.stage.robbery_triggered

# Neither ingredient alone nor protein disables the athlete.
for item in ('protein', 'sleeping_pills', 'coffee'):
    game_framework.change_mode(play_mode)
    play_mode.dialogue.pages = []
    actor = play_mode.player
    guard = play_mode.npcs[1]
    actor.pickup(item)
    play_mode.stage.current_room = guard.room
    actor.x, actor.y = guard.x, guard.y
    press(sdl.SDLK_e)
    assert actor.held_item == (None if item == 'coffee' else item) and guard.working
    assert not guard.sleeping and not play_mode.stage.athlete_unavailable
print('PASS: both ingredient orders, drop/recovery, sleep, robbery and invalid gifts')

# Scripted scenes use explicit advancement and pause reconstruction updates.
from dialogue import WELCOME, ATHLETE_SLEEP, ATHLETE_TESTIMONY, SECURITY
game_framework.change_mode(play_mode)
assert play_mode.dialogue.active
assert play_mode.dialogue.pages[0][0] == '김재현 (집주인)'
old = play_mode.player.x, play_mode.player.y
play_mode.player.keys.add(sdl.SDLK_d)
play_mode.update()
assert (play_mode.player.x, play_mode.player.y) == old
play_mode.draw()
play_mode.get_events = lambda: [SimpleNamespace(type=lib.SDL_KEYDOWN, key=sdl.SDLK_RETURN)]
while play_mode.dialogue.active:
    play_mode.handle_events()
assert not play_mode.player.keys
# Directing E to the expert opens a speaker-labelled conversation.
expert = play_mode.npcs[2]
play_mode.stage.current_room = expert.room
play_mode.player.x, play_mode.player.y = expert.x, expert.y
play_mode.get_events = lambda: [SimpleNamespace(type=lib.SDL_KEYDOWN, key=sdl.SDLK_e)]
play_mode.handle_events()
assert play_mode.dialogue.active and play_mode.stage.security_disabled
assert any('밖에' in ' '.join(lines) for _, lines in play_mode.dialogue.pages)
play_mode.dialogue.pages = []
# Coffee remains obtainable even if the ordinary serving has been consumed.
chef = play_mode.npcs[3]
play_mode.stage.current_room = chef.room
play_mode.player.x, play_mode.player.y = chef.x, chef.y
play_mode.handle_events()
assert play_mode.player.held_item == 'coffee'
assert play_mode.dialogue.active
print('PASS: greeting, paused dialogue, expert script and coffee refill')

# Surface items have accessible pickup spots distinct from their display spots.
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
expert = play_mode.npcs[2]
assert expert.room == 'security_room'
play_mode.stage.current_room = expert.room
assert all(play_mode.stage.can_move(*point) for point in expert.path)
for index in (0, 1, 2):
    obj = play_mode.items[index]
    play_mode.stage.current_room = obj.room
    assert obj.display_position is not None
    assert play_mode.stage.can_move(obj.x, obj.y)
    play_mode.player.x, play_mode.player.y = obj.x, obj.y
    assert play_mode._nearest_interactable() is obj
assert set(EVIDENCE) == set(ROOMS)
from investigation import Investigation
for room_name, (_, point, _) in EVIDENCE.items():
    case = Investigation()
    play_mode.investigation = case
    play_mode.stage.current_room = room_name
    play_mode.player.x, play_mode.player.y = ROOMS[room_name].point(*point)
    # No free first inspection; every room follows the same resource rule.
    press(ord('h'))
    assert not case.active and case.charges == 0
    case.charges = 1
    press(ord('h'))
    assert case.active and case.charges == 0
    press(sdl.SDLK_e)
    assert room_name in case.notes
    play_mode.draw()
    press(ord('n'))
    assert case.notebook
    play_mode.draw()
    press(sdl.SDLK_ESCAPE)
    press(ord('h'))
    assert not case.active
    press(ord('h'))
    assert case.active and case.charges == 0
    press(ord('h'))
# First conversation only introduces the photographer's maintenance skills.
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
photographer = play_mode.npcs[4]
play_mode.stage.current_room = photographer.room
play_mode.player.x, play_mode.player.y = photographer.x, photographer.y
press(sdl.SDLK_e)
assert not play_mode.stage.photographer_busy and photographer.room == 'banquet'
assert play_mode.stage.photographer_introduced
assert play_mode.stage.photographer_remaining == 0
assert any('감시 카메라' in ' '.join(lines) for _, lines in play_mode.dialogue.pages)
assert play_mode.dialogue.pages[-1][0] == '주인공'
assert '다시 말을 걸어' in ' '.join(play_mode.dialogue.pages[-1][1])
play_mode.dialogue.pages = []
# Seeing only the security console is insufficient; a real camera must be seen.
play_mode.stage.observe_device('camera')
play_mode._interact_npc(photographer)
assert not play_mode.stage.photographer_busy
assert any('직접 보고' in ' '.join(lines) for _, lines in play_mode.dialogue.pages)
play_mode.dialogue.pages = []
play_mode.stage.current_room = 'hall'
play_mode._observe_current_room()
assert 'hall' in play_mode.stage.observed_cameras
play_mode.stage.current_room = photographer.room
start = photographer.room, photographer.x, photographer.y
play_mode._interact_npc(photographer)
assert play_mode.camera_choices == ('hall',) and not play_mode.stage.photographer_busy
press(sdl.SDLK_RETURN)
assert play_mode.stage.photographer_busy and play_mode.stage.photographer_remaining == 45
assert (photographer.room, photographer.x, photographer.y) == start
assert photographer.patrol == [('hall', (920, 790), 45.0)]
assert play_mode.dialogue.active
assert any('초점' in ' '.join(lines) for _, lines in play_mode.dialogue.pages)
# A repeated conversation must not refresh the preparation effect.
play_mode.stage.photographer_remaining = 30
play_mode._interact_npc(photographer)
assert play_mode.stage.photographer_remaining == 30
play_mode.dialogue.pages = []
for _ in range(600):
    photographer.update(.05)
assert photographer.room == 'hall'
goal = ROOMS['hall'].point(920, 790)
assert hypot(photographer.x - goal[0], photographer.y - goal[1]) < 5
# Even a camera seen before the first conversation must not dispatch the photographer.
import game_settings
for mode in ('normal', 'hard'):
    game_settings.select_difficulty(mode)
    game_framework.change_mode(play_mode)
    play_mode.dialogue.pages = []
    photographer = play_mode.npcs[4]
    play_mode.stage.current_room = photographer.room
    play_mode.player.x, play_mode.player.y = photographer.x, photographer.y
    play_mode.stage.observe_camera('hall')
    old_patrol = list(photographer.patrol)
    old_working = photographer.working
    press(sdl.SDLK_e)
    assert play_mode.stage.photographer_introduced
    assert not play_mode.stage.photographer_busy
    assert play_mode.stage.photographer_remaining == 0
    assert photographer.patrol == old_patrol and photographer.working == old_working
    # Enter/E while the dialogue is open only advances pages, never dispatches.
    while play_mode.dialogue.active:
        play_mode.get_events = lambda: [SimpleNamespace(type=lib.SDL_KEYDOWN, key=sdl.SDLK_e)]
        play_mode.handle_events()
    assert not play_mode.stage.photographer_busy
    press(sdl.SDLK_e)
    assert play_mode.camera_choices == ('hall',) and not play_mode.stage.photographer_busy
    press(sdl.SDLK_RETURN)
    assert play_mode.stage.photographer_busy and play_mode.stage.photographer_remaining == 45
    play_mode.dialogue.pages = []
    play_mode.stage.photographer_remaining = 30
    play_mode._interact_npc(photographer)
    assert play_mode.stage.photographer_remaining == 30
    # Restart makes the next conversation an introduction again.
    game_framework.change_mode(play_mode)
    assert not play_mode.stage.photographer_introduced
    play_mode.dialogue.pages = []
    play_mode.stage.finish_preparation()
    play_mode._interact_npc(play_mode.npcs[4])
    assert not play_mode.stage.photographer_introduced
    assert not play_mode.stage.photographer_busy
game_settings.select_difficulty('normal')
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
print('PASS: photographer introduction, observed-camera follow-up, busy cooldown and per-run reset in both difficulties')
# The table itself blocks, the new south/north approach lanes stay open.
play_mode.stage.current_room = 'banquet'
for point in ((770, 220), (770, 427), (585, 298), (992, 298)):
    assert play_mode.stage.can_move(*ROOMS['banquet'].point(*point)), point
print('PASS: distributed expert, surface pickups, all-room clues and equipment dialogue')

assert not any(obj.room == 'foyer' for obj in play_mode.items)
print('PASS: no loose item bottles in the foyer')

# Title settings flow into the new run and retry uses the same selection.
import game_settings
game_framework.change_mode(title_mode)
def title_key(key):
    title_mode.get_events = lambda: [SimpleNamespace(type=lib.SDL_KEYDOWN, key=key)]
    title_mode.handle_events()
assert game_settings.difficulty == 'normal'
title_key(sdl.SDLK_RIGHT)
assert game_settings.difficulty == 'hard' and game_settings.preparation_seconds == 60
title_key(sdl.SDLK_DOWN)
title_key(sdl.SDLK_LEFT)
assert game_settings.preparation_seconds == 45
for _ in range(40):
    title_key(sdl.SDLK_LEFT)
assert game_settings.preparation_seconds == 30
for _ in range(40):
    title_key(sdl.SDLK_RIGHT)
assert game_settings.preparation_seconds == 300
title_key(sdl.SDLK_UP)
title_key(sdl.SDLK_LEFT)
assert game_settings.difficulty == 'normal' and game_settings.preparation_seconds == 180
game_settings.select_difficulty('hard')
game_settings.adjust_time(-1)
game_framework.change_mode(play_mode)
assert play_mode.stage.preparation_remaining == 45
assert play_mode.stage.difficulty == 'hard'
play_mode.update()
assert play_mode.stage.preparation_remaining == 45  # Welcome scene pauses.
play_mode.dialogue.pages = []
game_framework.frame_time = 0.5
play_mode.update()
assert play_mode.stage.preparation_remaining == 44.5
play_mode.investigation.notebook = True
play_mode.update()
assert play_mode.stage.preparation_remaining == 44.5
play_mode.investigation.notebook = False
play_mode.stage.preparation_remaining = 0.25
play_mode.update()
assert not play_mode.stage.can_prepare and play_mode.stage.preparation_remaining == 0
expert = play_mode.npcs[2]
play_mode.stage.current_room = expert.room
play_mode.player.x, play_mode.player.y = expert.x, expert.y
press(sdl.SDLK_e)
assert not play_mode.stage.security_disabled
play_mode.dialogue.pages = []
# The code route still opens the safe after the preparation timeout.
play_mode.stage.current_room = 'vault'
safe = play_mode.props[0]
play_mode.player.x, play_mode.player.y = safe.x, safe.y
press(sdl.SDLK_e)
for key in [*map(ord, play_mode.stage.safe_code), sdl.SDLK_RETURN]:
    play_mode._handle_safe_input(SimpleNamespace(type=lib.SDL_KEYDOWN, key=key))
assert play_mode.stage.safe_open
game_framework.change_mode(play_mode)
assert play_mode.stage.preparation_remaining == 45 and play_mode.stage.can_prepare
play_mode.dialogue.pages = []
play_mode.stage.finish_preparation()
play_mode.update()
assert play_mode.stage.preparation_remaining == 45
game_settings.select_difficulty('normal')
print('PASS: difficulty UI, custom times, limits, pause, expiration, code route and reset')

# Dropping an already obtained tool after timeout must not destroy access to it.
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
play_mode.stage.finish_preparation()
play_mode.player.pickup('knife')
press(sdl.SDLK_q)
assert play_mode.items[-1].dropped
press(sdl.SDLK_e)
assert play_mode.player.held_item == 'knife'
print('PASS: previously obtained tools can be dropped and recovered after preparation')

# Robbery escape starts on actual jewel pickup, not just safe opening.
from pursuit import Pursuit, path_to, clear_segment, walkable
from math import hypot

def ready_robbery():
    game_framework.change_mode(play_mode)
    play_mode.dialogue.pages = []
    owner = play_mode.npcs[0]
    assert owner.room == 'vault'
    assert all(walkable('vault', *point) for point in owner.path)
    play_mode.stage.athlete_unavailable = True
    play_mode.stage.security_disabled = True
    photographer = play_mode.npcs[4]
    play_mode.stage.observe_camera('hall')
    play_mode._interact_npc(photographer)
    play_mode.dialogue.pages = []
    play_mode._interact_npc(photographer)
    play_mode._choose_camera('hall')
    play_mode.dialogue.pages = []
    play_mode.player.pickup('knife')
    play_mode.stage.current_room = owner.room
    play_mode.player.x, play_mode.player.y = owner.x, owner.y
    press(sdl.SDLK_e)
    assert play_mode.stage.safe_open and not play_mode.pursuit.active
    safe = play_mode.props[0]
    play_mode.player.x, play_mode.player.y = safe.x, safe.y
    press(sdl.SDLK_e)
    assert play_mode.player.held_item == 'jewel'
    assert play_mode.pursuit.active
    assert {n.character for n in play_mode.pursuit.pursuers} == {'it_expert', 'planner'}
    play_mode.stage.photographer_busy = False
    play_mode.stage.photographer_remaining = 0
    play_mode.pursuit.start(play_mode.stage, play_mode.npcs)
    assert {n.character for n in play_mode.pursuit.pursuers} == {'it_expert', 'planner', 'photographer'}
    return play_mode.pursuit

chase = ready_robbery()
assert chase.delay == 1.5
positions = [(n.room, n.x, n.y) for n in chase.pursuers]
# Ordinary NPC updates must not also move pursuers along their old patrol.
for n in chase.pursuers:
    n.update(0.5)
assert positions == [(n.room, n.x, n.y) for n in chase.pursuers]
play_mode.investigation.notebook = True
play_mode.update()
assert chase.delay == 1.5
play_mode.investigation.notebook = False
play_mode._speak((('상황', '잠시 정지'),))
play_mode.update()
assert chase.delay == 1.5
play_mode.dialogue.pages = []
# Dropping the jewel never cancels pursuit or restarts the reaction timer.
press(sdl.SDLK_q)
assert chase.active
press(sdl.SDLK_e)
assert chase.delay == 1.5

# Each study NPC follows doors all the way to the foyer, never through furniture.
for character in ('it_expert', 'planner', 'photographer'):
    chase = ready_robbery()
    npc = next(n for n in chase.pursuers if n.character == character)
    chase.pursuers = [npc]
    play_mode.stage.current_room = 'foyer'
    actor = play_mode.player
    actor.x, actor.y = ROOMS['foyer'].point(233, 357)
    visited = {npc.room}
    caught = None
    for _ in range(600):
        before = npc.room, npc.x, npc.y
        caught = chase.update(0.05, play_mode.stage, actor)
        visited.add(npc.room)
        assert walkable(npc.room, npc.x, npc.y), (character, npc.room, npc.x, npc.y)
        if before[0] == npc.room:
            assert clear_segment(npc.room, before[1:], (npc.x, npc.y))
        if caught:
            break
    assert caught is npc, (character, npc.room, visited)
    assert 'foyer' in visited and len(visited) >= 2, visited

# A route around the banquet table contains collision-free bends.
room = ROOMS['banquet']
a, b = room.point(600, 290), room.point(940, 290)
route = path_to('banquet', a, b)
assert route and len(route) > 1
for destination in route:
    assert clear_segment('banquet', a, destination)
    a = destination

# Capturing switches to failure; a legitimate exit still produces detective speech.
chase = ready_robbery()
chase.delay = 0
captor = chase.pursuers[0]
play_mode.stage.current_room = captor.room
play_mode.player.x, play_mode.player.y = captor.x, captor.y
play_mode.update()
assert game_framework.current_mode is result_mode and not result_mode.victory
assert '붙잡혔습니다' in result_mode.reason
result_mode.draw()
chase = ready_robbery()
play_mode.stage.current_room = 'foyer'
play_mode.player.x, play_mode.player.y = ROOMS['foyer'].point(233, 440)
play_mode.stage.exit_attempted = True
play_mode.update()
assert result_mode.victory and '현관으로 빠져나갔을 겁니다.' in result_mode.reason
result_mode.draw()
# Retry and the code route keep study actors on their normal schedules.
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
assert not play_mode.pursuit.active and not any(n.pursuing for n in play_mode.npcs)
play_mode.stage.current_room = 'vault'
play_mode.entered_code = play_mode.stage.safe_code
play_mode.input_code_mode = True
play_mode._handle_safe_input(SimpleNamespace(type=lib.SDL_KEYDOWN, key=sdl.SDLK_RETURN))
safe = play_mode.props[0]
play_mode.player.x, play_mode.player.y = safe.x, safe.y
press(sdl.SDLK_e)
assert play_mode.player.held_item == 'jewel' and not play_mode.pursuit.active
assert not any(n.pursuing for n in play_mode.npcs)
print('PASS: vault owner, jewel-triggered pursuit, pause, collision-safe multi-room chase, capture, endings and quiet code route')

# Expanded room graph has a real kitchen/study loop and reciprocal walkable doors.
from pursuit import next_door
assert len(ROOMS) == 9
assert next_door('kitchen', 'study').target == 'service'
assert next_door('hall', 'vault').target == 'security_lobby'
for room_name, room in ROOMS.items():
    for door in room.doors:
        if door.target not in ROOMS:
            continue
        assert any(d.target == room_name for d in ROOMS[door.target].doors)
        x, y = room.point(*door.point)
        approach = x - door.direction[0] * 20, y - door.direction[1] * 20
        assert walkable(room_name, *approach), (room_name, door.label)
        assert walkable(door.target, *ROOMS[door.target].point(*door.arrival))
        # Every usable door is connected to every other exit in that room.
        for other in room.doors:
            ox, oy = room.point(*other.point)
            endpoint = ox - other.direction[0] * 20, oy - other.direction[1] * 20
            assert path_to(room_name, approach, endpoint), (room_name, door.label, other.label)

# All scheduled NPCs actually reach their rooms, pause, and remain on walkable floor.
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
for npc in play_mode.npcs[1:]:
    visited, paused = {npc.room}, False
    for _ in range(1800):
        before = npc.room, npc.x, npc.y
        npc.update(0.05)
        visited.add(npc.room)
        paused |= npc.patrol_wait > 0
        assert walkable(npc.room, npc.x, npc.y), (npc.character, npc.room, npc.x, npc.y)
        if before[0] == npc.room:
            assert clear_segment(npc.room, before[1:], (npc.x, npc.y))
    assert {stop[0] for stop in npc.patrol} <= visited, (npc.character, visited)
    assert paused, npc.character

# Camera warning, repeated detection, public access, blindness behind furniture.
from surveillance import Surveillance, sight_clear, WARNING_SECONDS
from math import atan2, pi
s = Stage(current_room='security_lobby')
actor = Player(s)
actor.x, actor.y = ROOMS['security_lobby'].point(620, 160)
actor.held_item = 'knife'
monitor = Surveillance()
camera = next(c for c in monitor.cameras if c.room == 'security_lobby')
camera.sweep = 0
camera.base_angle = atan2(actor.y - camera.y, actor.x - camera.x)
assert camera.sees(actor)
monitor.update(0.5, s, actor)
assert s.suspicion == 0 and camera.exposure == 0.5
monitor.update(0.5, s, actor)
assert s.suspicion == 1
s.update(2.5)
monitor.update(0.01, s, actor)
assert s.suspicion == 2
# A public area does not become restricted merely because a camera sees it.
s.current_room = 'hall'
camera.room = 'hall'
actor.held_item = None
monitor.update(2, s, actor)
assert s.suspicion == 2 and camera.exposure == 0
# Brief exposure can be escaped before it produces any penalty.
s.current_room = 'security_lobby'
camera.room = 'security_lobby'
actor.held_item = 'knife'
s.invulnerability_timer = 0
monitor.update(0.5, s, actor)
camera.base_angle += 3.14
monitor.update(0.1, s, actor)
assert camera.exposure == 0 and s.suspicion == 2
# The central lobby pillar is both cover and a collision obstacle.
room = ROOMS['security_lobby']
assert not sight_clear('security_lobby', room.point(735, 245), room.point(220, 245))
assert sight_clear('security_lobby', room.point(735, 340), room.point(220, 340))
# The hall camera is restored at its original position and detects visible tools.
assert {c.room for c in monitor.cameras} == {'hall', 'security_lobby', 'service'}
hall_stage = Stage(current_room='hall')
hall_actor = Player(hall_stage)
hall_actor.held_item = 'knife'
hall_actor.x, hall_actor.y = ROOMS['hall'].point(840, 820)
hall_camera = next(c for c in monitor.cameras if c.room == 'hall')
assert (hall_camera.x, hall_camera.y) == ROOMS['hall'].point(920, 745)
assert hall_camera.base_angle == -pi / 2 and hall_camera.sweep == .8
hall_camera.sweep = 0
hall_camera.base_angle = atan2(hall_actor.y - hall_camera.y, hall_actor.x - hall_camera.x)
assert hall_camera.sees(hall_actor)
monitor.update(1, hall_stage, hall_actor)
assert hall_stage.suspicion == 1
hall_actor.held_item = None
monitor.update(1, hall_stage, hall_actor)
assert hall_stage.suspicion == 1 and hall_camera.exposure == 0
# The staff-only corridor retains restricted-area detection for empty hands.
s.current_room = 'service'
s.security_disabled = True
actor.held_item = None
actor.x, actor.y = ROOMS['service'].point(700, 220)
camera = next(c for c in monitor.cameras if c.room == 'service')
camera.sweep = 0
camera.base_angle = atan2(actor.y - camera.y, actor.x - camera.x)
assert camera.sees(actor)
s.invulnerability_timer = 0
monitor.update(1, s, actor)
assert s.suspicion == 3
monitor.disable()
remaining = monitor.disabled_remaining
monitor.update(2, s, actor)
assert s.suspicion == 3 and monitor.disabled_remaining == remaining - 2
assert all(c.exposure == 0 for c in monitor.cameras)
# An already exposed camera stops recording as soon as the robbery starts.
monitor.disabled_remaining = 0
camera.exposure = WARNING_SECONDS - .1
s.robbery_triggered = True
actor.held_item = 'jewel'
for _ in range(60):
    s.update(.1)
    monitor.update(.1, s, actor)
assert s.suspicion == 3 and camera.exposure == 0
assert s.hazard_of(actor) is None

# Expert only bypasses the alarm; the separate console stops cameras temporarily.
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
expert = play_mode.npcs[2]
play_mode._interact_npc(expert)
assert play_mode.stage.security_disabled and play_mode.surveillance.disabled_remaining == 0
play_mode.dialogue.pages = []
console = next(p for p in play_mode.props if p.name == 'camera_console')
play_mode.stage.current_room = console.room
play_mode.player.x, play_mode.player.y = console.x, console.y
press(sdl.SDLK_e)
assert play_mode.surveillance.disabled_remaining == 45
# Notebook/aftermath/dialogue pause camera movement and shutdown timer alike.
play_mode.investigation.notebook = True
old_angle = play_mode.surveillance.cameras[0].angle
play_mode.update()
assert play_mode.surveillance.disabled_remaining == 45
assert play_mode.surveillance.cameras[0].angle == old_angle
play_mode.investigation.notebook = False
play_mode.stage.finish_preparation()
play_mode.surveillance.disabled_remaining = 0
press(sdl.SDLK_e)
assert play_mode.surveillance.disabled_remaining == 0

# Photographer returns to their normal route after the diversion expires.
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
play_mode.stage.observe_camera('hall')
play_mode._interact_npc(play_mode.npcs[4])
play_mode.dialogue.pages = []
play_mode._interact_npc(play_mode.npcs[4])
play_mode._choose_camera('hall')
assert play_mode.stage.photographer_busy
play_mode.dialogue.pages = []
play_mode.stage.photographer_remaining = 0.1
game_framework.frame_time = 0.2
play_mode.update()
assert not play_mode.stage.photographer_busy
assert play_mode.npcs[4].patrol and play_mode.npcs[4].patrol[0][0] == 'banquet'
for name in ROOMS:
    play_mode.stage.current_room = name
    play_mode.draw()
# Restart clears camera alert, shutdown timer and new NPC states.
game_framework.change_mode(play_mode)
assert play_mode.surveillance.disabled_remaining == 0
assert not play_mode.stage.photographer_introduced
assert all(c.exposure == 0 for c in play_mode.surveillance.cameras)
print('PASS: nine-room loop, reciprocal doors, multi-room patrols, camera warning/occlusion/cooldown, independent console, pause and reset')

# LEC18 BT semantics: reactive priority, interruption and per-NPC blackboards.
import py_trees
from py_trees.common import Status

game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
expert, planner = play_mode.npcs[2], play_mode.npcs[5]
assert isinstance(expert.bt, py_trees.trees.BehaviourTree)
assert not expert.bt.root.memory
assert next(n for n in expert.bt.root.iterate() if n.name == 'Patrol').memory
assert not next(n for n in expert.bt.root.iterate() if n.name == 'Chase').memory
# Start a long patrol segment, then interrupt it before reaching its destination.
expert.set_patrol([('security_lobby', (620, 340), 2), ('security_room', (720, 220), 2)])
expert.update(0.1)
index = expert.patrol_index
assert index == 0
original_destination = expert.brain.blackboard.target
planner.update(0.1)
planner_destination = planner.brain.blackboard.target
assert expert.brain.namespace != planner.brain.namespace
assert 'Move To Patrol Location' in expert.brain.snapshot()
# A normal/code-route run cannot enable Chase even if the player is nearby.
play_mode.stage.current_room = expert.room
play_mode.player.x, play_mode.player.y = expert.x, expert.y
assert not play_mode.pursuit.start(play_mode.stage, play_mode.npcs)
assert not expert.pursuing
play_mode.stage.robbery_triggered = True
play_mode.stage.jewel_taken = True
assert play_mode.pursuit.start(play_mode.stage, play_mode.npcs)
play_mode.pursuit.delay = 0
play_mode.pursuit.pursuers = [expert]
play_mode.stage.current_room = 'hall'
play_mode.player.x, play_mode.player.y = ROOMS['hall'].point(840, 820)
play_mode.pursuit.update(0.05, play_mode.stage, play_mode.player)
assert next(n for n in expert.bt.root.iterate() if n.name == 'Chase').status == Status.RUNNING
assert expert.patrol_index == index
assert planner.brain.blackboard.target == planner_destination
# A disabled/sleeping actor preempts Chase without moving or catching anyone.
expert.sleeping = True
before = expert.room, expert.x, expert.y
assert play_mode.pursuit.update(0.2, play_mode.stage, play_mode.player) is None
assert (expert.room, expert.x, expert.y) == before
assert next(n for n in expert.bt.root.iterate() if n.name == 'Unavailable').status == Status.SUCCESS
# Chase condition is checked again immediately; patrol resumes the same stop.
expert.sleeping = False
expert.pursuing = False
play_mode.pursuit.active = False
expert.update(0.05)
assert expert.patrol_index == index
assert expert.brain.blackboard.target == original_destination
assert next(n for n in expert.bt.root.iterate() if n.name == 'Patrol').status == Status.RUNNING
# Index is advanced only after reaching the intended stop and looking around.
for _ in range(1200):
    expert.update(0.05)
    if expert.patrol_index != index:
        break
assert expert.patrol_index == 1
assert expert.room == 'security_lobby'
assert hypot(expert.x - original_destination[0], expert.y - original_destination[1]) < 3
# Reset/mode change unregisters AI targets rather than leaving stale global state.
namespace = expert.brain.namespace
play_mode.finish()
assert not any(key.startswith(namespace + '/') for key in py_trees.blackboard.Blackboard.storage)
print('PASS: py_trees priorities, memory settings, isolated blackboards, sleep interruption, patrol resume and cleanup')

# The quiet route's date can be inferred from ordinary records, without H charges.
import re
from investigation import PUZZLE_RECORDS, SceneRecord

game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
case = play_mode.investigation
assert case.charges == 0 and not case.records
actor = play_mode.player
actor.pickup('coffee')
for document in case.documents:
    play_mode.stage.current_room = document.room
    actor.x, actor.y = document.x, document.y
    assert walkable(document.room, document.x, document.y)
    assert play_mode._nearest_interactable() is document
    assert '[E]' in play_mode._interaction_hint(document)
    press(sdl.SDLK_e)
    assert document.record_id in case.records
    assert actor.held_item == 'coffee' and case.charges == 0
    assert document.visible and play_mode.dialogue.active
    remaining = play_mode.stage.preparation_remaining
    play_mode.update()
    assert play_mode.stage.preparation_remaining == remaining
    play_mode.draw()
    while play_mode.dialogue.active:
        play_mode.dialogue.advance()
    count = len(case.records)
    press(sdl.SDLK_e)
    assert len(case.records) == count
    while play_mode.dialogue.active:
        play_mode.dialogue.advance()
# A conversation no longer gives either the full date or its safe-code relation.
play_mode._interact_npc(play_mode.npcs[5])
spoken = ' '.join(' '.join(lines) for _, lines in play_mode.dialogue.pages)
assert '개관' in spoken and '금고' not in spoken
assert not re.search(r'\d', spoken)
play_mode.dialogue.pages = []
# Ordinary records and H findings coexist; neither overwrites the other.
case.notes['foyer'] = ('시험 흔적', ('기록', '유지'))
assert len(case.notebook_entries()) == len(case.documents) + 1
press(ord('n'))
assert case.notebook
for page in range(len(case.notebook_entries())):
    case.note_page = page
    play_mode.draw()
press(sdl.SDLK_ESCAPE)
assert not case.notebook
# Safe inspection records the inscription and shows month/day entry, without spending H.
actor.drop()
play_mode.stage.current_room = 'vault'
safe = play_mode.props[0]
actor.x, actor.y = safe.x, safe.y
press(sdl.SDLK_e)
assert play_mode.input_code_mode and 'opening_plaque' in case.records
assert case.charges == 0
while play_mode.dialogue.active:
    play_mode.dialogue.advance()
play_mode.draw()
press(sdl.SDLK_ESCAPE)
press(ord('n'))
assert case.notebook and len(case.notebook_entries()) == len(case.documents) + 2
press(sdl.SDLK_ESCAPE)
# Derive month and day independently rather than obtain a complete answer from one NPC.
month_lines = ' '.join(case.records['event_month'][2])
day_lines = ' '.join(case.records['entry_day'][2])
assert '저택 개관 행사 · 표식: 월계수' in month_lines and '저택 개관 행사 · 표식: 월계수' in day_lines
code = re.search(r'(\d+)월', month_lines).group(1).zfill(2) + re.search(r'(\d+)일', day_lines).group(1).zfill(2)
assert code == play_mode.stage.safe_code
press(sdl.SDLK_e)
assert play_mode.input_code_mode and not play_mode.dialogue.active
for key in [*map(ord, '0000'), sdl.SDLK_RETURN]:
    press(key)
assert not play_mode.stage.safe_open
press(sdl.SDLK_e)
for key in [*map(ord, code), sdl.SDLK_RETURN]:
    press(key)
assert play_mode.stage.safe_open and not play_mode.stage.robbery_triggered
press(sdl.SDLK_e)
assert actor.held_item == 'jewel' and not play_mode.pursuit.active
# Finish the code route and ensure the same ending and reset contracts remain.
play_mode.stage.current_room = 'foyer'
actor.x, actor.y = ROOMS['foyer'].point(233, 440)
play_mode.stage.exit_attempted = True
play_mode.update()
assert result_mode.victory
assert '사람들의 눈을 피해' in result_mode.reason
# Retry resets ordinary records, H notes and paper visibility together.
game_framework.change_mode(play_mode)
assert not play_mode.investigation.records and not play_mode.investigation.notes
assert all(d.visible for d in play_mode.investigation.documents)
# Reading papers after preparation expires remains possible and doesn't reopen preparation.
play_mode.dialogue.pages = []
play_mode.stage.finish_preparation()
document = play_mode.investigation.documents[0]
play_mode.stage.current_room = document.room
play_mode.player.x, play_mode.player.y = document.x, document.y
press(sdl.SDLK_e)
assert document.record_id in play_mode.investigation.records
assert not play_mode.stage.can_prepare
print('PASS: separate E records, free/repeatable reading, notebook coexistence, inscription, inferred date, manual safe input, code ending and reset')

# UTF-8 text uses the bundled font and both keypad rows are centred explicitly.
import ui
import safe_keypad
assert Path(ui._font_path()) == BASE / 'assets/fonts/CrimeGameUI.otf'
assert ui.text_width('금고', 18) == ui.text_width('금고', 18)
long_feedback = '암호를 다시 확인해 주세요. ' * 20
assert ui.text_width(ui.fit_text(long_feedback, 360, 16), 16) <= 360
assert ui.fit_text(long_feedback, 360, 16).endswith('…')
centred = []
original_centred = safe_keypad.text_centered
try:
    safe_keypad.text_centered = lambda *args: centred.append(args)
    safe_keypad.draw_keypad('4826', long_feedback)
finally:
    safe_keypad.text_centered = original_centred
for digit, left in zip('4826', (321, 382, 494, 555)):
    assert any(c[:3] == (left + 28, 454, digit) for c in centred)
for key, box in safe_keypad.BUTTONS.items():
    if key == 'close':
        continue
    label = {'delete': '지우기', 'confirm': '확인'}.get(key, key)
    x0, y0, x1, y1 = box
    assert any(c[:3] == ((x0 + x1) / 2, (y0 + y1) / 2, label) for c in centred)
assert any(c[1] == 416 and c[2].endswith('…') for c in centred)
print('PASS: bundled Korean font, NFC text, bounded feedback and centred keypad labels/digits')

# Mouse keypad and keyboard share one safe input path; SDL y is top-origin.
from safe_keypad import BUTTONS, button_at
from rooms import SCREEN_H
for action, (left, bottom, right, top) in BUTTONS.items():
    assert button_at((left + right) / 2, (bottom + top) / 2) == action
    assert button_at(left, bottom) == action
    assert button_at(right, top) == action
assert button_at(10, 10) is None

def open_keypad():
    play_mode.stage.current_room = 'vault'
    safe = play_mode.props[0]
    play_mode.player.x, play_mode.player.y = safe.x, safe.y
    press(sdl.SDLK_e)
    while play_mode.dialogue.active:
        play_mode.dialogue.advance()
    assert play_mode.input_code_mode

def click_key(action, button=1, event_type=None):
    left, bottom, right, top = BUTTONS[action]
    event = SimpleNamespace(type=sdl.SDL_MOUSEBUTTONDOWN if event_type is None else event_type,
                            button=button, x=int((left + right) / 2),
                            y=SCREEN_H - 1 - int((bottom + top) / 2))
    play_mode.get_events = lambda: [event]
    play_mode.handle_events()

game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
open_keypad()
click_key('1', button=3)
assert play_mode.entered_code == ''
click_key('1', event_type=sdl.SDL_MOUSEMOTION)
assert play_mode.hovered_safe_key == '1' and play_mode.entered_code == ''
click_key('delete')
click_key('confirm')
assert play_mode.input_code_mode and not play_mode.stage.safe_open
assert play_mode.safe_feedback
click_key('1')
press(ord('1'))
click_key('2')
press(ord('5'))
click_key('9')
assert play_mode.entered_code == '1125'
remaining = play_mode.stage.preparation_remaining
npc_positions = [(n.room, n.x, n.y) for n in play_mode.npcs]
play_mode.update()
assert remaining == play_mode.stage.preparation_remaining
assert npc_positions == [(n.room, n.x, n.y) for n in play_mode.npcs]
play_mode.draw()
for _ in range(4): click_key('delete')
for digit in play_mode.stage.safe_code: click_key(digit)
click_key('confirm')
assert play_mode.stage.safe_open and not play_mode.input_code_mode
assert not play_mode.pursuit.active
# An incorrect attempt stays open, clears digits and offers another attempt.
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
open_keypad()
for digit in '0000':
    click_key(digit)
click_key('confirm')
assert play_mode.input_code_mode and not play_mode.stage.safe_open
assert play_mode.entered_code == '' and play_mode.safe_feedback
play_mode.draw()
click_key('7')
assert not play_mode.safe_feedback
click_key('delete')
assert play_mode.entered_code == ''
click_key('8')
press(sdl.SDLK_BACKSPACE)
assert play_mode.entered_code == ''
# Background clicks do not leak to world interaction or close the modal.
play_mode.get_events = lambda: [SimpleNamespace(type=sdl.SDL_MOUSEBUTTONDOWN, button=1, x=10, y=10)]
play_mode.handle_events()
assert play_mode.input_code_mode and play_mode.entered_code == ''
click_key('2')
click_key('close')
assert not play_mode.input_code_mode and play_mode.entered_code == ''
open_keypad()
assert play_mode.entered_code == '' and not play_mode.safe_feedback
for digit in play_mode.stage.safe_code:
    click_key(digit)
press(sdl.SDLK_RETURN)
assert play_mode.stage.safe_open and not play_mode.input_code_mode
print('PASS: keypad geometry, SDL mouse coordinates, hover, mixed input, length cap, retry, delete, cancel and paused world')


# Service passage portals must not bounce a player back while a direction is held.
# Test real Player.update movement, not just walkable endpoints or graph links.
for source, start, key, destination in (
        ('kitchen', (1300, 185), sdl.SDLK_w, 'service'),
        ('service', (50, 245), sdl.SDLK_a, 'kitchen'),
        ('study', (73, 840), sdl.SDLK_a, 'service'),
        ('service', (750, 245), sdl.SDLK_d, 'study')):
    portal_stage = Stage(current_room=source, service_discovered=True)
    walker = Player(portal_stage)
    walker.x, walker.y = ROOMS[source].point(*start)
    walker.keys.add(key)
    transitions = []
    previous_room = source
    for _ in range(12):
        walker.update(0.05)
        assert portal_stage.can_move(walker.x, walker.y)
        if portal_stage.current_room != previous_room:
            transitions.append(portal_stage.current_room)
            previous_room = portal_stage.current_room
    assert transitions == [destination], (source, key, transitions)
    assert portal_stage.current_room == destination
print('PASS: held-key kitchen/service/study crossings in both directions without bounce-back')

# The staff route must be discovered, not entered by silently walking into a wall.
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
assert not play_mode.stage.service_discovered
play_mode.stage.current_room = 'kitchen'
actor = play_mode.player
actor.x, actor.y = ROOMS['kitchen'].point(1300, 185)
actor.keys.add(sdl.SDLK_w)
for _ in range(12):
    actor.update(0.05)
assert play_mode.stage.current_room == 'kitchen'
actor.keys.clear()
# Captions reveal a work door, not its destination, until it has been investigated.
captions = []
original_text = play_mode.text
play_mode.text = lambda x, y, value, *args: captions.append(value)
play_mode.draw()
assert '작업용 문' in captions and '사용인 복도' not in captions
play_mode.text = original_text
# A locked door cannot be opened by inspection, a memo, or H alone.
actor.x, actor.y = ROOMS['kitchen'].point(1300, 179)
assert play_mode._nearest_interactable().name == 'work_door_kitchen'
press(sdl.SDLK_e)
assert not play_mode.stage.service_discovered and not play_mode.stage.service_key_obtained
assert play_mode.dialogue.active
while play_mode.dialogue.active:
    play_mode.dialogue.advance()
case = play_mode.investigation
memo = next(d for d in case.documents if d.record_id == 'delivery_memo')
play_mode.stage.current_room = memo.room
actor.x, actor.y = memo.x, memo.y
assert play_mode._nearest_interactable() is memo
press(sdl.SDLK_e)
assert not play_mode.stage.service_discovered and 'delivery_memo' in case.records
assert any('서랍' in line for line in case.records['delivery_memo'][2])
assert case.charges == 0
while play_mode.dialogue.active:
    play_mode.dialogue.advance()
# Collect from the actual cabinet surface while holding a tool; never lose it.
def collect_service_key():
    play_mode.stage.current_room = 'security_lobby'
    drawer = next(p for p in play_mode.props if p.name == 'service_key_drawer')
    play_mode.player.x, play_mode.player.y = ROOMS['security_lobby'].point(400, 325)
    assert play_mode.stage.can_move(play_mode.player.x, play_mode.player.y)
    assert play_mode._nearest_interactable() is drawer
    press(sdl.SDLK_e)
    while play_mode.dialogue.active:
        play_mode.dialogue.advance()
    return drawer

actor.held_item = 'knife'
drawer = collect_service_key()
assert play_mode.stage.service_key_obtained and actor.held_item == 'knife'
assert 'service_key' in case.records and not play_mode.stage.service_discovered
before = len(case.records)
press(sdl.SDLK_e)
assert len(case.records) == before and actor.held_item == 'knife'
while play_mode.dialogue.active:
    play_mode.dialogue.advance()
play_mode.stage.current_room = 'kitchen'
actor.x, actor.y = ROOMS['kitchen'].point(1300, 179)
press(sdl.SDLK_e)
assert play_mode.stage.service_discovered and play_mode.stage.service_key_obtained
assert actor.held_item == 'knife' and case.charges == 0
while play_mode.dialogue.active:
    play_mode.dialogue.advance()
actor.keys.add(sdl.SDLK_w)
for _ in range(12):
    actor.update(.05)
assert play_mode.stage.current_room == 'service'
actor.keys.clear()
play_mode.stage.current_room = 'kitchen'
captions = []
play_mode.text = lambda x, y, value, *args: captions.append(value)
play_mode.draw()
assert '사용인 복도' in captions
play_mode.text = original_text
# Shelves prevent a straight run and provide genuine camera occlusion.
room = ROOMS['service']
a, b = room.point(750, 245), room.point(50, 245)
assert not clear_segment('service', a, b)
route = path_to('service', a, b)
assert route and len(route) > 1
for point in route:
    assert clear_segment('service', a, point)
    a = point
monitor = Surveillance()
camera = next(c for c in monitor.cameras if c.room == 'service')
s = Stage(current_room='service', service_discovered=True)
actor = Player(s)
actor.x, actor.y = room.point(400, 245)
camera.sweep = 0
camera.base_angle = atan2(actor.y - camera.y, actor.x - camera.x)
assert actor.held_item is None and camera.sees(actor)
monitor.update(1.0, s, actor)
assert s.suspicion == 1  # The staff-only corridor is monitored even without a tool.
actor.x, actor.y = room.point(450, 310)
assert walkable('service', actor.x, actor.y)
assert not sight_clear('service', (camera.x, camera.y), (actor.x, actor.y))
monitor.update(0.1, s, actor)
assert camera.exposure == 0 and s.suspicion == 1
monitor.disable()
actor.x, actor.y = room.point(400, 245)
s.invulnerability_timer = 0
monitor.update(1.0, s, actor)
assert s.suspicion == 1 and monitor.disabled_remaining == 44.0
# NPCs know the staff route and can pursue through it before player discovery.
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
expert = play_mode.npcs[2]
expert.move_to_room('kitchen', [(1300, 185)])
play_mode.stage.robbery_triggered = True
play_mode.stage.jewel_taken = True
play_mode.stage.current_room = 'study'
actor = play_mode.player
actor.x, actor.y = ROOMS['study'].point(350, 840)
assert not play_mode.stage.service_discovered
chase = play_mode.pursuit
chase.start(play_mode.stage, play_mode.npcs)
chase.pursuers = [expert]
chase.delay = 0
visited = {expert.room}
for _ in range(600):
    caught = chase.update(0.05, play_mode.stage, actor)
    visited.add(expert.room)
    assert walkable(expert.room, expert.x, expert.y)
    if caught:
        break
assert caught is expert and {'service', 'study'} <= visited
assert not play_mode.stage.service_discovered
# Retry resets both the key and the lock; the route memo remains available.
game_framework.change_mode(play_mode)
assert not play_mode.stage.service_discovered and not play_mode.stage.service_key_obtained
assert any(d.record_id == 'delivery_memo' for d in play_mode.investigation.documents)
print('PASS: locked staff door, memo/key search, reusable key, shelf detour, camera cover/shutdown and NPC pursuit')

# Use actual held movement across the entire banquet/kitchen doorway, not just its centre.
for source, destination, key in (('banquet', 'kitchen', sdl.SDLK_a),
                                  ('kitchen', 'banquet', sdl.SDLK_d)):
    room = ROOMS[source]
    door = next(d for d in room.doors if d.target == destination)
    assert door.span == 36
    left, bottom, right, top = door.opening_bounds(room)
    assert abs((top - bottom) / 2 - door.span * room.scale) < 0.001
    _, caption_y = door.caption_position(room)
    assert caption_y > top
    for offset in (-34, -26, -13, 0, 13, 26, 34):
        for dt in (0.01, 0.05):
            passage_stage = Stage(current_room=source)
            walker = Player(passage_stage)
            x, y = room.point(door.point[0], door.point[1] + offset)
            walker.x, walker.y = x - door.direction[0] * 44, y
            assert passage_stage.can_move(walker.x, walker.y)
            walker.keys.add(key)
            transitions = []
            previous_room = source
            for _ in range(round(0.65 / dt)):
                walker.update(dt)
                assert passage_stage.can_move(walker.x, walker.y)
                if passage_stage.current_room != previous_room:
                    transitions.append(passage_stage.current_room)
                    previous_room = passage_stage.current_room
            assert transitions == [destination], (source, offset, dt, transitions)
    # A wider trigger must still reject movement into the wall outside its frame.
    for offset in (-45, 45):
        passage_stage = Stage(current_room=source)
        walker = Player(passage_stage)
        x, y = room.point(door.point[0], door.point[1] + offset)
        walker.x, walker.y = x - door.direction[0] * 44, y
        walker.keys.add(key)
        for _ in range(15):
            walker.update(0.05)
        assert passage_stage.current_room == source
# Every connection has an explicit renderable frame in the same coordinate space.
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
for name, room in ROOMS.items():
    play_mode.stage.current_room = name
    for door in room.doors:
        left, bottom, right, top = door.opening_bounds(room)
        px, py = room.point(*door.point)
        assert left < px < right and bottom < py < top
    play_mode.draw()
print('PASS: full-width banquet/kitchen crossings at two frame rates, wall rejection, visible frames and non-overlapping captions')

# Door captions use the measured glyph width with balanced, small margins.
from ui import text_width
original_rectangle, original_text = play_mode.draw_rectangle, play_mode.text
try:
    for source in ('hall', 'banquet'):
        game_framework.change_mode(play_mode)
        play_mode.stage.current_room = source
        captions, rectangles = [], []
        play_mode.text = lambda *args: captions.append(args)
        play_mode.draw_rectangle = lambda *args, **kwargs: rectangles.append(args)
        play_mode.draw()
        boxes = [r for r in rectangles if r[4:8] == (31, 24, 23, 245)]
        assert len(boxes) == len(ROOMS[source].doors)
        for box, door in zip(boxes, ROOMS[source].doors):
            if door.target == 'security_lobby':
                label = '경비 구역 · 출입 제한'
            else:
                label = door.label
            rendered = next(c for c in captions if c[2] == label)
            width = text_width(label, 15)
            assert box[2] - box[0] == width + 16
            assert 7 <= rendered[0] - box[0] <= 9
            assert 7 <= box[2] - (rendered[0] + width) <= 9
            assert 20 <= box[0] < box[2] <= 940
finally:
    play_mode.draw_rectangle, play_mode.text = original_rectangle, original_text
print('PASS: compact door captions with measured text width and balanced padding')

# Native passages are left exactly as painted; no open-door textures are drawn.
from door_art import door_manifest
from sprite import ASSETS, image_for
from mansion_art import SPRITES, furniture_image, SHEET, draw_extension
for name, entry in door_manifest().items():
    with Image.open(ASSETS / 'doors' / (name + '.png')) as image:
        assert image.mode == 'RGBA' and list(image.size) == entry['size']
        x, y, w, h = entry['clip']
        assert 0 <= x < x + w <= image.width and 0 <= y < y + h <= image.height
for name in SPRITES:
    texture = furniture_image(name)
    with Image.open(texture.src) as image:
        assert image.mode == 'RGBA'
        assert image.getchannel('A').getextrema() == (0, 255)
        assert sum(image.getchannel('A').histogram()[1:]) > image.width * image.height * .25
# Kitchen metal must stay opaque, and the restored table/crates must include
# their previously clipped tops without copying checkerboard floor fragments.
from mansion_art import kitchen_prop_image
with Image.open(SHEET) as source, Image.open(furniture_image('stove').src) as stove:
    sx, sy, _, _ = SPRITES['stove']
    assert stove.getpixel((650 - sx, 530 - sy)) == (*source.getpixel((650, 530))[:3], 255)
with Image.open(kitchen_prop_image('island').src) as island:
    assert island.getpixel((197 - 131, 223 - 219))[3] == 255  # mortar handle
    assert island.getpixel((160 - 131, 230 - 219))[3] == 255  # entire tabletop
    assert island.getpixel((180 - 131, 294 - 219))[3] == 0  # floor between legs
for name, point in (('crates', (40, 337)), ('small_crates', (85, 361)),
                    ('basket', (132, 363))):
    from mansion_art import KITCHEN_PROPS
    bounds, _ = KITCHEN_PROPS[name]
    with Image.open(kitchen_prop_image(name).src) as prop:
        assert prop.getpixel((point[0] - bounds[0], point[1] - bounds[1]))[3] == 255
print('PASS: intact kitchen furniture tops, opaque cooktop and transparent floor between table legs')
for discovered in (False, True):
    game_framework.change_mode(play_mode)
    play_mode.stage.service_discovered = discovered
    textures = [image_for(ASSETS / 'doors' / (name + '.png')) for name in ('front_open', 'side_open')]
    before = [len(t.drawn) for t in textures]
    for name in ROOMS:
        play_mode.stage.current_room = name
        play_mode.draw()
    assert [len(t.drawn) for t in textures] == before
    closed_image = image_for(ASSETS / 'doors' / 'front_closed.png')
    before = len(closed_image.drawn)
    play_mode.stage.current_room = 'kitchen'
    play_mode.draw()
    assert len(closed_image.drawn) == before + (0 if discovered else 1)
print('PASS: native passages have no open-door overlays, secret gate rendering, tileset furniture transparency and all-room rendering')

for name in ('service', 'security_lobby', 'security_room'):
    sheet = image_for(SHEET)
    before = len(sheet.drawn)
    draw_extension(ROOMS[name], name)
    calls = sheet.drawn[before:]
    assert calls and all(args[-2] > 0 and args[-1] > 0 for _, args in calls)
    for box in ROOMS[name].furniture:
        left, top, right, bottom = box[:4]
        cx, cy = ROOMS[name].point((left + right) / 2, (top + bottom) / 2)
        assert ROOMS[name].blocks_furniture(cx, cy, 11)
print('PASS: positive atlas draw sizes and furniture footprints retained in all three refurbished rooms')

# The requested topology is kitchen-up -> corridor-left-to-right -> study-left.
kitchen = ROOMS['kitchen']
service = ROOMS['service']
study = ROOMS['study']
up_gate = next(d for d in kitchen.doors if d.target == 'service')
assert up_gate.direction == (0, 1) and up_gate.point[1] == kitchen.floor[1]
assert next(d for d in service.doors if d.target == 'kitchen').direction == (-1, 0)
assert next(d for d in service.doors if d.target == 'study').direction == (1, 0)
assert next(d for d in study.doors if d.target == 'service').direction == (-1, 0)
for discovered in (False, True):
    for offset in (-25, -13, 0, 13, 25):
        s = Stage(current_room='kitchen', service_discovered=discovered)
        walker = Player(s)
        walker.x, walker.y = kitchen.point(up_gate.point[0] + offset, 195)
        walker.keys.add(sdl.SDLK_w)
        for _ in range(12):
            walker.update(.05)
            assert s.can_move(walker.x, walker.y)
        assert s.current_room == ('service' if discovered else 'kitchen')
# The same persistent key also opens the study-side gate.
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
assert not play_mode.stage.service_key_obtained
collect_service_key()
play_mode.stage.current_room = 'study'
play_mode.player.x, play_mode.player.y = study.point(73, 840)
assert play_mode._nearest_interactable().name == 'work_door_study'
press(sdl.SDLK_e)
assert play_mode.stage.service_discovered
print('PASS: top kitchen gate at full width, left-to-right staff corridor, study-left entrance and relocated E discovery')

# The key/door remain accessible after preparation, without replacing the held tool.
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
play_mode.stage.finish_preparation()
play_mode.player.held_item = 'coffee'
collect_service_key()
play_mode.stage.current_room = 'study'
play_mode.player.x, play_mode.player.y = ROOMS['study'].point(73, 840)
press(sdl.SDLK_e)
assert play_mode.stage.service_discovered and play_mode.player.held_item == 'coffee'
game_framework.change_mode(play_mode)
assert not play_mode.stage.service_key_obtained and not play_mode.stage.service_discovered
assert not play_mode.stage.observed_cameras

# Exact phase transitions and audio lifecycle using a recording mixer substitute.
from music import music, MusicBus
class TestMusic:
    def __init__(self, path):
        assert Path(path).is_file()
        self.path = Path(path).stem
        self.starts = self.stops = 0
        self.volume = 0
    def repeat_play(self): self.starts += 1
    def set_volume(self, value):
        assert 0 <= value <= 128
        self.volume = value
    def stop(self): self.stops += 1
music.shutdown()
lib.load_music = TestMusic
music.available = True
game_settings.music_muted = False
game_settings.music_volume = 56
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
assert music.current == 'calm' and music.cache['calm'].starts == 1
assert not play_mode.ambience.ended and not play_mode.ambience.banner_remaining
play_mode.stage.preparation_remaining = .01
game_framework.frame_time = .05
play_mode.update()
assert play_mode.ambience.ended and play_mode.ambience.banner_remaining > 0
assert music.target == 'urgent' and not play_mode.stage.robbery_triggered
for _ in range(20): play_mode.update()
assert music.current == 'urgent' and music.cache['urgent'].starts == 1
assert music.cache['calm'].stops == 1
starts = music.cache['urgent'].starts
for _ in range(10): play_mode.update()
assert music.cache['urgent'].starts == starts
play_mode.dialogue.start((('상황', '대화 중에도 음악 설정은 사용할 수 있다.'),))
before = play_mode.stage.preparation_remaining
assert music.handle_key(ord('m')) and music.cache['urgent'].volume == 0
for _ in range(30): music.handle_key(ord('+'))
assert game_settings.music_volume == 128
for _ in range(40): music.handle_key(ord('-'))
assert game_settings.music_volume == 0
music.handle_key(ord('m'))
game_settings.music_volume = 56
play_mode.update()
assert play_mode.stage.preparation_remaining == before
import result_mode
game_framework.change_mode(result_mode)
assert music.current is None
calm_starts = music.cache['calm'].starts
game_framework.change_mode(play_mode)
assert music.current == 'calm' and music.cache['calm'].starts == calm_starts + 1
assert not play_mode.ambience.ended and play_mode.ambience.banner_remaining == 0
# A manually finished preparation (safe-code success) uses the same presentation.
play_mode.entered_code = play_mode.stage.safe_code
play_mode._apply_safe_action('confirm')
assert play_mode.ambience.ended and music.target == 'urgent'
# Failed/missing audio hardware does not break the game or visual state.
def no_device(path): raise OSError('No audio device')
lib.load_music = no_device
silent = MusicBus()
silent.select('calm', immediate=True)
silent.update(.5)
assert not silent.available and silent.current is None
lib.load_music = TestMusic
print('PASS: calm/urgent fade, single expiry transition, early finish, mute/volume, pause, ending/retry and no-device fallback')

# A table-top memo must be readable from each actual walkable approach.
for facing, point in (('down', (520, 390)), ('left', (580, 437))):
    for preparing in (True, False):
        game_framework.change_mode(play_mode)
        play_mode.dialogue.pages = []
        play_mode.stage.current_room = 'banquet'
        if not preparing:
            play_mode.stage.finish_preparation()
        actor = play_mode.player
        actor.x, actor.y = ROOMS['banquet'].point(*point)
        actor.sprite.set_facing(facing)
        actor.held_item = 'knife'
        next(i for i in play_mode.items if i.item_name == 'knife').visible = False
        assert play_mode.stage.can_move(actor.x, actor.y), (facing, point)
        memo = next(d for d in play_mode.investigation.documents if d.record_id == 'delivery_memo')
        assert play_mode._nearest_interactable() is memo, (facing, point)
        assert play_mode._interaction_hint(memo) == '[E] 배식 동선 메모 조사'
        charges = play_mode.investigation.charges
        press(sdl.SDLK_e)
        assert play_mode.dialogue.active and not play_mode.stage.service_discovered
        assert 'delivery_memo' in play_mode.investigation.records
        assert actor.held_item == 'knife' and play_mode.investigation.charges == charges
# Reading cannot extend arbitrarily across the room.
actor.x, actor.y = ROOMS['banquet'].point(1000, 180)
assert play_mode._nearest_interactable() is not memo
# Other record types retain their original point-based interaction positions.
for doc in play_mode.investigation.documents:
    if doc.record_id != 'delivery_memo':
        assert doc.interaction_position(actor.x, actor.y) == (doc.x, doc.y)
print('PASS: delivery memo E access at the banquet sideboard before/after preparation, hint/route discovery, no consumption and range limit')

# The owner cannot max out suspicion while the player approaches to press E.
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
st, actor = play_mode.stage, play_mode.player
st.current_room = 'vault'
st.suspicion = 3
st.athlete_unavailable = True
st.security_disabled = True
st.photographer_busy = True
st.photographer_remaining = 45
owner = play_mode.npcs[0]
owner.set_patrol([])
owner.working = False  # Keep this controlled sight line stationary.
owner.can_see = lambda player: True
actor.x, actor.y = ROOMS['vault'].point(1330, 845)
actor.held_item = 'knife'
assert st.can_move(actor.x, actor.y)
# Other observers retain the usual knife penalty before the threat.
assert st.hazard_of(actor) == ('knife_outside_kitchen', 2)
assert st.notice(play_mode.npcs[2], actor) is None  # different room
for _ in range(60):
    game_framework.frame_time = .1
    play_mode.update()
    assert game_framework.current_mode is play_mode and st.suspicion == 3
assert play_mode._nearest_interactable() is owner
press(sdl.SDLK_e)
assert st.robbery_triggered and st.safe_open and actor.held_item is None
assert st.suspicion == 3
# Direct NPC detection is also suppressed during the escape phase.
owner.can_see = lambda player: True
actor.held_item = 'jewel'
assert st.notice(owner, actor) is None and st.suspicion == 3
print('PASS: owner knife approach/threat without suspicion, restored hall/lobby cameras, robbery camera immunity and retained staff camera')

# Every preparation combination must start a playable robbery, with real obstacles.
from itertools import product
for athlete_done, security_done, photo_done in product((False, True), repeat=3):
    game_framework.change_mode(play_mode)
    play_mode.dialogue.pages = []
    st = play_mode.stage
    st.athlete_unavailable = athlete_done
    st.security_disabled = security_done
    st.photographer_busy = photo_done
    st.photographer_remaining = 45 if photo_done else 0
    play_mode.npcs[1].sleeping = athlete_done
    actor = play_mode.player
    actor.held_item = 'knife'
    owner = play_mode.npcs[0]
    st.current_room = 'vault'
    actor.x, actor.y = owner.x, owner.y
    press(sdl.SDLK_e)
    assert game_framework.current_mode is play_mode and st.robbery_triggered
    assert st.alarm_active == (not security_done)
    expected = set()
    if not athlete_done: expected.add('athlete')
    if not photo_done: expected.add('photographer')
    if not security_done: expected.update(('it_expert', 'planner'))
    assert {n.character for n in play_mode.pursuit.pursuers} == expected
    safe = play_mode.props[0]
    actor.x, actor.y = safe.x, safe.y
    if not security_done:
        press(sdl.SDLK_e)
        assert actor.held_item is None and not play_mode.input_code_mode
        assert st.safe_open_remaining == 6 and not st.safe_open
        st.update(3)
        assert not st.safe_open
        st.update(3)
    press(sdl.SDLK_e)
    assert st.safe_open and actor.held_item == 'jewel'
    assert {'it_expert', 'planner'} <= {n.character for n in play_mode.pursuit.pursuers}
# Temporary photographer preparation suppresses pursuit until its actual expiry.
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
st = play_mode.stage
st.athlete_unavailable = st.security_disabled = st.photographer_busy = True
st.photographer_remaining = .1
st.robbery_outcome()
play_mode.pursuit.start(st, play_mode.npcs)
assert not play_mode.pursuit.active
st.update(.2)
play_mode.pursuit.start(st, play_mode.npcs)
assert {n.character for n in play_mode.pursuit.pursuers} == {'photographer'}
# An unprepared athlete really navigates and captures, rather than failing a check.
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
st = play_mode.stage
st.security_disabled = st.photographer_busy = True
st.photographer_remaining = 45
st.robbery_outcome()
chase = play_mode.pursuit
chase.start(st, play_mode.npcs)
assert [n.character for n in chase.pursuers] == ['athlete']
chase.delay = 0
st.current_room = 'foyer'
play_mode.player.x, play_mode.player.y = ROOMS['foyer'].point(233, 357)
for _ in range(600):
    caught = chase.update(.05, st, play_mode.player)
    if caught: break
assert caught is play_mode.npcs[1]
print('PASS: all 8 robbery preparations stay playable; alarm delay, early pursuit, delayed photographer and actual athlete capture')

# Furniture-backed tools use the same access rule, with explicit target cycling.
item_approaches = {
 'knife': [('down',(1260,270)),('up',(1260,373)),('right',(1208,332)),('left',(1337,332))],
 'sleeping_pills': [('down',(285,708)),('up',(285,843)),('right',(177,790)),('left',(332,790))],
 'coffee': [('down',(993,203)),('up',(993,270)),('right',(948,237))],
}
for item_name, approaches in item_approaches.items():
    for facing, point in approaches:
        game_framework.change_mode(play_mode)
        play_mode.dialogue.pages = []
        item = next(i for i in play_mode.items if i.item_name == item_name)
        st, actor = play_mode.stage, play_mode.player
        st.current_room = item.room
        actor.x, actor.y = ROOMS[item.room].point(*point)
        actor.sprite.set_facing(facing)
        assert st.can_move(actor.x, actor.y), (item_name, point)
        assert item in play_mode._interaction_candidates(), (item_name, point)
        for _ in range(len(play_mode._interaction_candidates())):
            if play_mode._nearest_interactable() is item: break
            press(9)
        assert play_mode._nearest_interactable() is item
        press(sdl.SDLK_e)
        assert actor.held_item == item_name and not item.visible
        press(sdl.SDLK_q)
        dropped = play_mode.items[-1]
        assert dropped.dropped and dropped.interaction_surface is None
        press(sdl.SDLK_e)
        assert actor.held_item == item_name
print('PASS: tools readable from every reachable furniture side, Tab disambiguation and physical dropped-item pickup')

# Spatial hints follow real walkable routes and unlock a hidden door through observation.
from aftermath import TRACES, reconstructed_path
for room_name, (_, point, _) in TRACES.items():
    room = ROOMS[room_name]
    assert walkable(room_name, *room.point(*point)), (room_name, point)
    route = reconstructed_path(room_name)
    assert len(route) > 1, room_name
    for a, b in zip(route, route[1:]):
        assert clear_segment(room_name, a, b), room_name
    case = Investigation()
    case.x, case.y = room.point(*point)
    case.inspect(room_name)
    assert room_name in case.trace_notes
    case.draw_scene(room_name)
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
st, case = play_mode.stage, play_mode.investigation
st.current_room = 'kitchen'
case.charges = 1
play_mode.player.x, play_mode.player.y = ROOMS['kitchen'].point(1300,185)
press(ord('h'))
assert case.active and case.charges == 0
case.x, case.y = ROOMS['kitchen'].point(*TRACES['kitchen'][1])
press(sdl.SDLK_e)
assert not st.service_discovered and not st.service_key_obtained and case.service_hint_found
assert 'kitchen' in case.trace_notes
# Ordinary evidence and extra traces remain separate, allowing new deductions.
for room_name, (_, point, _) in EVIDENCE.items():
    case.x, case.y = ROOMS[room_name].point(*point)
    case.inspect(room_name)
assert sum(entry[0] == '재구성 추론' for entry in case.notebook_entries()) == 2
assert case.charges == 0
print('PASS: walkable aftermath traces, H route clues without opening locks, separate notes and deductions')

# Do not introduce people/devices through global status flags before observation.
def status_text():
    captured = []
    original = play_mode.text
    play_mode.text = lambda x, y, value, *args: captured.append(value)
    try:
        play_mode.draw()
    finally:
        play_mode.text = original
    return '\n'.join(captured)

game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
st = play_mode.stage
assert not st.observed_npcs and not st.observed_devices
first = status_text()
assert '선수:' not in first and '사진작가:' not in first and '금고 경보:' not in first
assert not play_mode._known_status_entries()
# Flags alone do not reveal entities that have never appeared.
st.athlete_unavailable = st.security_disabled = st.photographer_busy = True
st.photographer_remaining = 25
assert not play_mode._known_status_entries()
# H snapshots do not count as meeting the real NPCs in that room.
st.current_room = 'hall'
play_mode.investigation.active = True
status_text()
assert 'athlete' not in st.observed_npcs
play_mode.investigation.active = False
# A hidden NPC does not count as observed either.
athlete = play_mode.npcs[1]
athlete.visible = False
status_text()
assert 'athlete' not in st.observed_npcs
athlete.visible = True
hall_text = status_text()
assert 'athlete' in st.observed_npcs and '선수: 수면 중' in hall_text
assert '사진작가:' not in hall_text and '금고 경보:' not in hall_text
assert 'camera' in st.observed_devices
st.current_room = 'foyer'
assert '선수: 수면 중' in status_text()  # Learned existence persists across rooms.
st.current_room = 'banquet'
banquet_text = status_text()
assert 'photographer' in st.observed_npcs and '카메라 점검 25초' in banquet_text
assert '금고 경보:' not in banquet_text
st.current_room = 'vault'
vault_text = status_text()
assert 'alarm' in st.observed_devices and '금고 경보: 점검 중' in vault_text
# A new run clears all observation; each Stage owns independent sets.
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
assert not play_mode.stage.observed_npcs and not play_mode.stage.observed_devices
one, two = Stage(), Stage()
one.observe_npc('athlete')
assert not two.observed_npcs
# Unknown pursuers do not leak their names or total count.
_, response = two.robbery_outcome()
assert '선수' not in response and '사진작가' not in response
# The memo is separated from the kitchen entrance and is readable at its new table.
memo = next(d for d in play_mode.investigation.documents if d.record_id == 'delivery_memo')
assert memo.room == 'banquet'
assert all(d.room != 'kitchen' or d.record_id != 'delivery_memo' for d in play_mode.investigation.documents)
play_mode.stage.current_room = 'banquet'
play_mode.player.x, play_mode.player.y = ROOMS['banquet'].point(580,437)
assert play_mode.stage.can_move(play_mode.player.x,play_mode.player.y)
assert play_mode._nearest_interactable() is memo
press(sdl.SDLK_e)
assert not play_mode.stage.service_discovered and 'delivery_memo' in play_mode.investigation.records
print('PASS: banquet memo, per-entity discovery, no initial/unseen/aftermath status leaks, persistence/reset and unnamed unseen pursuers')

# Evidence does not invent an interview with an NPC the player has never seen.
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
play_mode.stage.current_room = 'hall'
case = play_mode.investigation
case.active = True
case.x, case.y = ROOMS['hall'].point(*EVIDENCE['hall'][1])
press(sdl.SDLK_e)
assert not play_mode.dialogue.active
assert 'athlete' not in play_mode.stage.observed_npcs
assert '선수' not in ' '.join(case.notes['hall'][1])
case.active = False
play_mode._observe_current_room()
assert 'athlete' in play_mode.stage.observed_npcs
case.active = True
press(sdl.SDLK_e)
assert play_mode.dialogue.active
assert any('박준혁' in speaker for speaker, _ in play_mode.dialogue.pages)
print('PASS: unseen athlete has observation-only evidence; testimony unlocks after a real encounter')

# Sleeping removes the actual actor, its labels, interactions and witnessing.
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
athlete = play_mode.npcs[1]
play_mode.stage.current_room = athlete.room
actor = play_mode.player
actor.x, actor.y = athlete.x, athlete.y
actor.held_item = 'sleeping_coffee'
press(sdl.SDLK_e)
assert athlete.sleeping and not athlete.visible and not athlete.working
assert athlete not in play_mode._interaction_candidates()
assert not athlete.can_see(actor)
count = len(athlete.sprite.image.drawn)
athlete.draw()
assert len(athlete.sprite.image.drawn) == count
play_mode.stage.robbery_outcome()
play_mode.pursuit.start(play_mode.stage, play_mode.npcs)
assert athlete not in play_mode.pursuit.pursuers

# Real end/retry integration: two failures then success, without double counting.
from run_history import RunHistory, duration_text
tracked = RunHistory()
from player_records import PlayerRecords, records
prior_game_overs, prior_reconstructions = records.game_overs, records.reconstructions
play_mode.history = tracked
game_framework.change_mode(play_mode)
tracked.update(12)
play_mode._end(False, '검사용 실패')
assert tracked.failures == 1 and result_mode.run_summary.attempt == 1
assert records.game_overs == prior_game_overs + 1
assert PlayerRecords(records.path).game_overs == records.game_overs
result_mode.get_events = lambda: [SimpleNamespace(type=lib.SDL_KEYDOWN, key=sdl.SDLK_r)]
result_mode.handle_events()
assert tracked.failures == 1 and tracked.active and play_mode.npcs[1].visible
tracked.update(8)
play_mode._end(False, '두 번째 실패')
reloaded = RunHistory()
assert reloaded.failures == 0 and reloaded.total_seconds == 0
result_mode.handle_events()
tracked.update(30)
for record in ('event_month', 'entry_day', 'opening_plaque'):
    play_mode.investigation.collect_record(record)
play_mode.investigation.trace_notes['foyer'] = ('문턱의 발자국', ())
play_mode._end(True, '범인은 보석을 챙겨 현관으로 빠져나갔을 겁니다.')
summary = result_mode.run_summary
assert summary.won and summary.failures == 2 and summary.attempt == 3
assert summary.seconds == 30 and summary.total_seconds == 50
assert records.game_overs == prior_game_overs + 2
assert records.reconstructions == prior_reconstructions + 1
assert records.best_time(*play_mode.attempt_settings) <= 30
import record_ui
record_lines = []
original_record_text = record_ui.text
record_ui.text = lambda x, y, value, *args: record_lines.append(value)
result_mode.draw()
assert any(f'전체 게임 오버 {records.game_overs}회' in line for line in record_lines)
assert any('최단 재현' in line and '기록 없음' not in line for line in record_lines)
record_lines.clear()
title_mode.init()
title_mode.draw()
assert any(f'재현 성공 {records.reconstructions}회' in line for line in record_lines)
assert any('최단 재현' in line for line in record_lines)
record_ui.text = original_record_text
lines = []
original_result_text = result_mode.text
result_mode.text = lambda x, y, value, *args: lines.append(value)
result_mode.draw()
result_mode.text = original_result_text
assert any('3번의 시도 끝에 진실을 밝혔습니다.' in line for line in lines)
assert any('00:30' in line and '00:50' in line for line in lines)
play_mode._end(False, '중복 종료')
assert tracked.failures == 0 and result_mode.run_summary is summary
assert records.game_overs == prior_game_overs + 2
# Starting after a successful ending begins a fresh series.
result_mode.handle_events()
assert tracked.failures == 0 and tracked.total_seconds == 0
tracked.update(2)
play_mode._end(True, '첫 시도 성공')
assert result_mode.run_summary.attempt == 1 and result_mode.run_summary.failures == 0
# Withdrawal is an ending: reset the series and show no statistics.
result_mode.handle_events()
play_mode.finish()
assert tracked.failures == 0
play_mode.init()
before_withdrawal = records.path.read_bytes()
play_mode._end(False, '포기', abandoned=True)
assert records.path.read_bytes() == before_withdrawal
assert tracked.failures == 0 and tracked.total_seconds == 0
assert result_mode.run_summary is None
record_lines.clear()
record_ui.text = lambda x, y, value, *args: record_lines.append(value)
result_mode.draw()
record_ui.text = original_record_text
assert not record_lines
lines = []
result_mode.text = lambda x, y, value, *args: lines.append(value)
result_mode.draw()
result_mode.text = original_result_text
assert not any('시도 끝에' in line or '누적' in line or '이번 도전' in line for line in lines)
# The gameplay timer excludes dialogue, notebooks, keypad and aftermath.
result_mode.handle_events()
play_mode.dialogue.pages = []
game_framework.frame_time = .05
play_mode.update()
elapsed = tracked.seconds
play_mode.investigation.notebook = True
play_mode.update()
assert tracked.seconds == elapsed
play_mode.investigation.notebook = False
play_mode.input_code_mode = True
play_mode.update()
assert tracked.seconds == elapsed
play_mode.input_code_mode = False
play_mode.investigation.active = True
play_mode.update()
assert tracked.seconds == elapsed
play_mode.investigation.active = False
play_mode._speak((('상황', '일시 정지'),))
play_mode.update()
assert tracked.seconds == elapsed
# Ending a failed series by withdrawal must not carry old failures into a new run.
play_mode.dialogue.pages = []
play_mode._end(False, '검사용 실패')
assert tracked.failures == 1
result_mode.handle_events()
play_mode._end(False, '포기', abandoned=True)
assert tracked.failures == 0 and result_mode.withdrawal_ending
result_mode.handle_events()
play_mode._end(True, '포기 후 첫 시도 성공')
assert result_mode.run_summary.attempt == 1
# A new process ignores any legacy persistent-save file.
from tempfile import TemporaryDirectory
import subprocess
import os
with TemporaryDirectory() as temp:
    legacy = Path(temp) / 'old-history.json'
    legacy.write_text('{"failures":99,"total_seconds":999,"series_complete":false}')
    environment = dict(os.environ, CRIMEGAME_HISTORY_PATH=str(legacy))
    script = "from run_history import history; assert history.failures == 0; assert history.total_seconds == 0"
    subprocess.run([sys.executable, '-c', script], cwd=BASE, env=environment, check=True)
    assert '99' in legacy.read_text()  # It is neither loaded nor modified.
assert duration_text(125.9) == '02:05'
print('PASS: sleeping athlete disappears; in-session retry count, success/withdrawal reset, no withdrawal stats, fresh-process reset and paused time')

# Reproduce the reported vault exit: an opposing NPC is already at the doorway.
def door_escape_setup(dt):
    game_framework.change_mode(play_mode)
    play_mode.dialogue.pages = []
    st, actor = play_mode.stage, play_mode.player
    st.current_room = 'vault'
    st.robbery_triggered = st.safe_open = st.jewel_taken = True
    st.security_disabled = True
    actor.held_item = 'jewel'
    door = st.room.doors[0]
    x, y = st.room.point(*door.point)
    actor.x, actor.y = x + 24, y
    expert = next(n for n in play_mode.npcs if n.character == 'it_expert')
    expert.move_to_room(door.target, [door.arrival])
    opposing = next(d for d in ROOMS[door.target].doors if d.target == 'vault')
    x, y = ROOMS[door.target].point(*opposing.point)
    expert.x, expert.y = x - opposing.direction[0] * 20, y - opposing.direction[1] * 20
    for npc in play_mode.npcs:
        npc.visible = npc is expert
    play_mode.pursuit.start(st, play_mode.npcs)
    play_mode.pursuit.delay = 0
    actor.keys.add(sdl.SDLK_a)
    game_framework.frame_time = dt
    play_mode.update()
    assert st.current_room == 'security_lobby' and st.capture_grace == 1.0
    assert game_framework.current_mode is play_mode
    assert hypot(actor.x - expert.x, actor.y - expert.y) < 22
    return st, actor, expert

for dt in (1 / 30, 1 / 60):
    st, actor, expert = door_escape_setup(dt)
    position = expert.x, expert.y
    # A window is useful only if the NPC lets the player gain some distance.
    for _ in range(int(.8 / dt)):
        play_mode.update()
        assert game_framework.current_mode is play_mode
        assert (expert.x, expert.y) == position
    assert hypot(actor.x - expert.x, actor.y - expert.y) > 100
    # A paused notebook must not spend the escape window.
    remaining = st.capture_grace
    play_mode.investigation.notebook = True
    play_mode.update()
    assert st.capture_grace == remaining
    play_mode.investigation.notebook = False

    st, actor, expert = door_escape_setup(dt)
    actor.keys.clear()
    # Staying at the doorway is still dangerous once the short window expires.
    for _ in range(int(1.2 / dt)):
        play_mode.update()
        if game_framework.current_mode is result_mode:
            break
    assert game_framework.current_mode is result_mode and not result_mode.victory

# Picking up the actual jewel with E preserves a held escape direction.
game_framework.change_mode(play_mode)
play_mode.dialogue.pages = []
st, actor = play_mode.stage, play_mode.player
st.current_room = 'vault'
st.robbery_triggered = st.safe_open = st.security_disabled = True
safe = next(prop for prop in play_mode.props if prop.name == 'safe')
actor.x, actor.y = safe.x, safe.y
actor.keys.add(sdl.SDLK_a)
play_mode._interact_prop(safe)
assert actor.held_item == 'jewel' and sdl.SDLK_a in actor.keys
assert play_mode.pursuit.active

# A pursuer arriving at the same point waits during its own crossing grace.
expert = next(n for n in play_mode.npcs if n.character == 'it_expert')
opposing = next(d for d in ROOMS['security_lobby'].doors if d.target == 'vault')
expert.move_to_room('security_lobby', [(750, 245)])
x, y = ROOMS['security_lobby'].point(*opposing.point)
expert.x, expert.y = x - 20, y
actor.x, actor.y = ROOMS['vault'].point(*opposing.arrival)
chase = play_mode.pursuit
chase.pursuers = [expert]
chase.delay = chase.crossing_grace[expert] = 0
assert chase.update(1 / 60, st, actor) is None and expert.room == 'vault'
position = expert.x, expert.y
actor.x += 50
assert chase.update(.1, st, actor) is None and (expert.x, expert.y) == position
game_framework.change_mode(play_mode)
assert play_mode.stage.capture_grace == 0
print('PASS: doorway escape at 30/60 FPS, pause/expiry/reset, pursuer entry spacing time and held movement on jewel pickup')

# Hard mode changes specific NPCs, even when preparation time is customised.
from npc import NPC
expected_profiles = {'athlete': (200, 1.8), 'it_expert': (225, 1.5),
                     'photographer': (210, 1.8)}
for role, (sight_range, cooldown) in expected_profiles.items():
    observers = [NPC(role, role, 'hall', [(650, 800)], difficulty=mode)
                 for mode in ('normal', 'hard')]
    ordinary, alert = observers
    visitor = Player(Stage(current_room='hall', difficulty='hard'))
    for observer in observers:
        observer.sprite.set_facing('right')
    visitor.x, visitor.y = alert.x + 190, alert.y
    assert not ordinary.can_see(visitor) and alert.can_see(visitor)
    assert alert.sensitivity['sight_range'] == sight_range
    assert alert.sensitivity['notice_cooldown'] == cooldown
    # Wider peripheral vision, with a blind area behind the NPC.
    visitor.x, visitor.y = alert.x + 5, alert.y + 100
    assert not ordinary.can_see(visitor) and alert.can_see(visitor)
    visitor.x, visitor.y = alert.x - 60, alert.y
    assert not ordinary.can_see(visitor) and not alert.can_see(visitor)
    visitor.x, visitor.y = alert.x + sight_range + 1, alert.y
    assert not alert.can_see(visitor)
    # Looking more carefully does not allow sight through shelves.
    for observer in observers:
        observer.move_to_room('service', [(250, 180)])
        observer.sprite.set_facing('right')
    visitor.x, visitor.y = ROOMS['service'].point(370, 180)
    assert not clear_segment('service', (alert.x, alert.y), (visitor.x, visitor.y))
    assert not ordinary.can_see(visitor) and not alert.can_see(visitor)
    for observer in observers:
        observer.brain.close()

for role in ('owner', 'chef', 'planner'):
    ordinary = game_settings.npc_sensitivity(role, 'normal')
    assert ordinary == game_settings.npc_sensitivity(role, 'hard')

# Observe the same real guard twice: hard notices again sooner, with no extra
# points per observation and no automatic penalty for an innocent visitor.
for mode, expected_suspicion in [('normal', 1), ('hard', 2)]:
    st = Stage(current_room='security_lobby', difficulty=mode)
    actor = Player(st)
    guard = NPC('it_expert', 'guard', st.current_room, [(620, 340)], difficulty=mode)
    guard.sprite.set_facing('left')
    actor.x, actor.y = guard.x - 60, guard.y
    assert st.notice(guard, actor) is not None and st.suspicion == 1
    st.update(1.6)
    st.notice(guard, actor)
    assert st.suspicion == expected_suspicion
    st.invulnerability_timer = 0
    st.security_disabled = True
    assert st.notice(guard, actor) is None  # Ordinary visitor, no hazard.
    actor.held_item = 'jewel'
    guard.sleeping = True
    assert st.notice(guard, actor) is None
    guard.sleeping = False
    st.robbery_triggered = True
    assert st.notice(guard, actor) is None
    guard.brain.close()

game_settings.select_difficulty('hard')
game_settings.adjust_time(8)  # 180 seconds, but still hard NPCs.
game_framework.change_mode(play_mode)
assert play_mode.stage.preparation_remaining == 180 and play_mode.stage.difficulty == 'hard'
for npc in play_mode.npcs:
    assert npc.difficulty == 'hard'
    assert npc.sensitivity['heightened'] == (npc.character in expected_profiles)
before = play_mode.npcs[2].sensitivity.copy()
game_settings.npc_sensitivity('it_expert', 'hard')['sight_range'] = 1
assert play_mode.npcs[2].sensitivity == before  # Profiles cannot mutate each other.
game_framework.change_mode(play_mode)
assert play_mode.stage.difficulty == 'hard' and play_mode.npcs[2].sensitivity == before
# The earlier doorway fix must still protect the player in hard mode.
st, actor, expert = door_escape_setup(1 / 60)
assert expert.sensitivity['heightened'] and st.capture_grace == 1
actor.keys.clear()
play_mode.update()
assert game_framework.current_mode is play_mode
game_settings.select_difficulty('normal')
game_framework.change_mode(play_mode)
assert all(not npc.sensitivity['heightened'] for npc in play_mode.npcs)
assert play_mode.stage.capture_grace == 0
print('PASS: hard NPC type sensitivity, distance/angle/cover, repeated noticing, no innocent/sleep/robbery penalties, custom time, retry/reset and doorway safety')

# New cases vary the code, while every retry keeps exactly the same documents.
from case_scenario import CaseScenario
from investigation import Investigation
from reconstruction import build_report
import re
for scenario in (CaseScenario(1, 9), CaseScenario(12, 28), CaseScenario(11, 25)):
    case = Investigation(scenario)
    month = case.collect_record('event_month')[2]
    day = case.collect_record('entry_day')[2]
    code = (re.search(r'(\d+)월', ' '.join(month)).group(1).zfill(2) +
            re.search(r'(\d+)일', ' '.join(day)).group(1).zfill(2))
    assert code == Stage(case=scenario).safe_code
    assert not any('{' in line for doc in case.documents for line in doc.lines)
series = RunHistory()
series.start_attempt()
original = series.case
series.finish_attempt(False)
series.start_attempt()
assert series.case is original
series.finish_attempt(True)
series.start_attempt()
assert series.case.code != original.code
last = series.case.code
series.finish_attempt(False, abandoned=True)
series.start_attempt()
assert series.case.code != last

# Inspecting room scenery and collecting the actual clue are distinct.
st = Stage(case=CaseScenario(1, 9))
case = Investigation(st.case)
case.unlocked.update(ROOMS)
report = build_report(st, case)
assert report.supported == 0 and not report.complete
assert all('1월' not in detail and '9일' not in detail for _, _, detail in report.steps)
lines = []
result_mode.configure(True, report.ending, summary=series.finish_attempt(True), report=report)
result_mode.text = lambda x, y, value, *args: lines.append(value)
result_mode.draw()
result_mode.text = original_result_text
assert '탈출 재현 성공' in lines and any('탈출 경로를 재현' in value for value in lines)
assert not any('진실을 밝혔습니다' in value for value in lines)
for record in ('event_month', 'entry_day', 'opening_plaque'):
    case.collect_record(record)
report = build_report(st, case)
assert report.supported == 1 and '1월' in report.steps[0][2] and '9일' in report.steps[0][2]
case.trace_notes['foyer'] = ('문턱의 겹친 발자국', ())
assert build_report(st, case).complete
st.robbery_triggered = True
assert not build_report(st, case).complete  # A date does not prove the knife route.
case.notes['kitchen'] = ('비어 있는 칼 자리', ())
assert build_report(st, case).complete
case.notes['study'] = ('뜯긴 약 포장지', ())
assert not any('음료' in label for label, _, _ in build_report(st, case).steps)
st.athlete_unavailable = True
assert any('음료' in label and verified for label, verified, _ in build_report(st, case).steps)
st.service_used = st.camera_disabled_used = True
case.collect_record('delivery_memo');case.collect_record('service_key')
case.trace_notes['security_room'] = ('단말 앞의 자국', ())
report = build_report(st, case)
assert len(report.steps) == 5 and report.complete
result_mode.configure(True, report.ending, report=report)
result_mode.get_events = lambda: [SimpleNamespace(type=lib.SDL_KEYDOWN, key=ord('n'))]
result_mode.handle_events()
assert result_mode.show_evidence
result_mode.draw()
result_mode.get_events = lambda: [SimpleNamespace(type=lib.SDL_KEYDOWN, key=sdl.SDLK_RIGHT)]
result_mode.handle_events()
assert result_mode.evidence_page == 1
result_mode.draw()
result_mode.configure(False, '검사용 실패')
assert result_mode.reconstruction is None and not result_mode.show_evidence

def quiet_theft():
    game_settings.select_difficulty('normal')
    game_framework.change_mode(play_mode)
    play_mode.dialogue.pages = []
    st, actor = play_mode.stage, play_mode.player
    st.current_room = 'hall'
    st.safe_open = st.jewel_taken = True
    st.finish_preparation()
    actor.held_item = 'jewel'
    for npc in play_mode.npcs:
        npc.visible = False
    return st, actor

st, actor = quiet_theft()
guard = next(n for n in play_mode.npcs if n.character == 'athlete')
guard.set_patrol([])
guard.move_to_room('hall', [(650, 800)])
guard.sprite.set_facing('right');guard.visible = True
actor.x, actor.y = guard.x + 15, guard.y
st.suspicion, st.invulnerability_timer = 3, 2.5
game_framework.frame_time = 1 / 60
play_mode.update()
assert game_framework.current_mode is play_mode  # A reaction window, not instant death.
assert st.jewel_witnessed and st.jewel_witnesses == {'athlete'}
assert not st.robbery_triggered and not st.alarm_active and st.suspicion == 3
assert play_mode.pursuit.pursuers == [guard]
delay = play_mode.pursuit.delay
play_mode.update()
assert play_mode.pursuit.delay < delay  # Repeated seeing does not reset pursuit.
# More NPCs join only when they actually witness the jewel, even during cooldown.
chef = next(n for n in play_mode.npcs if n.character == 'chef')
chef.set_patrol([]);chef.move_to_room('hall', [(650, 800)])
chef.visible = True;chef.sprite.set_facing('right')
play_mode.update()
assert set(st.jewel_witnesses) == {'athlete', 'chef'}
assert set(play_mode.pursuit.pursuers) == {guard, chef}
assert not any(n.pursuing for n in play_mode.npcs if n not in (guard, chef))
# Dropping the jewel cannot erase eyewitnesses or cancel an active chase.
actor.drop()
assert play_mode.pursuit.observe_jewel(st, actor, play_mode.npcs) is None
assert play_mode.pursuit.active and st.jewel_witnessed
door = next(d for d in st.room.doors if d.target == 'banquet')
actor.x, actor.y = st.room.point(*door.point)
assert st.cross_door(actor, *door.direction) and st.capture_grace == 1
# A persistent eyewitness can follow through doors and eventually capture.
actor.keys.clear()
actor.x, actor.y = ROOMS['foyer'].point(233, 357)
st.current_room = 'foyer'
captor = None
for _ in range(900):
    st.update(.05)
    captor = play_mode.pursuit.update(.05, st, actor)
    if captor: break
assert captor in (guard, chef)

# No witness through a shelf, behind the NPC, while asleep, or during inspection.
for mode in ('normal', 'hard'):
    st = Stage(current_room='service', difficulty=mode)
    actor = Player(st);actor.held_item = 'jewel'
    observer = NPC('photographer', 'observer', 'service', [(250, 180)], difficulty=mode)
    observer.sprite.set_facing('right')
    actor.x, actor.y = ROOMS['service'].point(370, 180)
    chase = Pursuit()
    assert chase.observe_jewel(st, actor, [observer]) is None and not chase.active
    observer.move_to_room('hall', [(650, 800)]);st.current_room = 'hall'
    actor.x, actor.y = observer.x - 50, observer.y
    assert chase.observe_jewel(st, actor, [observer]) is None
    actor.x = observer.x + 50
    observer.sleeping = True
    assert chase.observe_jewel(st, actor, [observer]) is None
    observer.sleeping = False;st.photographer_busy = True
    assert chase.observe_jewel(st, actor, [observer]) is None
    st.photographer_busy = False;observer.visible = False
    assert chase.observe_jewel(st, actor, [observer]) is None
    observer.visible = True;observer.room = 'kitchen'
    assert chase.observe_jewel(st, actor, [observer]) is None
    observer.room = 'hall'
    assert chase.observe_jewel(st, actor, [observer]) is not None and observer.pursuing
    observer.brain.close()

# The exposed-code ending reports exposure; the next attempt clears all witnesses.
st, actor = quiet_theft()
st.jewel_witnessed = True;st.jewel_witnesses.add('athlete')
st.current_room = 'foyer';st.exit_attempted = True
play_mode.update()
assert result_mode.victory and '목격당' in result_mode.reason
assert result_mode.reconstruction.route == '잠입 후 발각'
game_framework.change_mode(play_mode)
assert not play_mode.stage.jewel_witnessed and not play_mode.stage.jewel_witnesses
assert not play_mode.pursuit.active and not play_mode.investigation.records
# Leading zeros and changing the case date affect the real keypad, not just text.
play_mode.dialogue.pages = []
play_mode.stage.case = CaseScenario(1, 9)
play_mode.investigation = Investigation(play_mode.stage.case)
play_mode.stage.current_room = 'vault'
safe = next(prop for prop in play_mode.props if prop.name == 'safe')
play_mode._interact_prop(safe)
play_mode.dialogue.pages = []
for digit in '1125': play_mode._apply_safe_action(digit)
play_mode._apply_safe_action('confirm')
assert not play_mode.stage.safe_open and play_mode.safe_feedback
for digit in '0109': play_mode._apply_safe_action(digit)
play_mode._apply_safe_action('confirm')
assert play_mode.stage.safe_open

# A camera recording is not an NPC eyewitness and cannot recruit distant people.
st = Stage(current_room='hall')
actor = Player(st);actor.held_item = 'jewel'
cameras = Surveillance()
for camera in cameras.cameras: camera.sees = lambda player: True
cameras.update(1.1, st, actor)
assert st.suspicion == 1 and not st.jewel_witnessed
assert not Pursuit().active

# A busy photographer still returns to ordinary patrol during someone else's chase.
st, actor = quiet_theft()
st.jewel_witnessed = True
guard = play_mode.npcs[1];guard.visible = True
play_mode.pursuit._add(guard)
photo = play_mode.npcs[4]
photo.set_patrol([('hall', (920, 790), 45)])
st.photographer_busy, st.photographer_remaining = True, .01
game_framework.frame_time = .05
play_mode.update()
assert not st.photographer_busy and photo.patrol == play_mode._patrol_for('photographer')
assert photo not in play_mode.pursuit.pursuers
print('PASS: case-specific codes/documents and retry stability, evidence/action ending reports, paging, quiet-theft eyewitness-only chase, reaction grace, cover, drop persistence and reset')
