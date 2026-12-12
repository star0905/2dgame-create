"""Verify sighting memory separately from the continuous final escape chase."""
from pathlib import Path
from math import hypot

# Reuse the existing no-window IO contract without executing its test suite.
support = Path(__file__).with_name('headless_verify.py')
exec(compile(support.read_text(encoding='utf-8').split('from sprite import SpriteAnimator')[0],
             str(support), 'exec'), {'__file__': str(support)})

from npc import NPC
from stage import Stage
from player import Player
from pursuit import Pursuit, grid_for, clear_segment
from rooms import ROOMS
import game_framework as gf
import play_mode as pm

points = list(grid_for('study')[0].values())
start, seen = next((a, b) for a in points for b in points
                   if 65 < hypot(a[0]-b[0], a[1]-b[1]) < 85 and clear_segment('study', a, b))


def face(n, p):
    dx, dy = p.x-n.x, p.y-n.y
    n.sprite.set_facing(('right' if dx > 0 else 'left') if abs(dx) > abs(dy)
                       else ('up' if dy > 0 else 'down'))


def actors(mode='hard', role='it_expert'):
    stage = Stage(current_room='study', difficulty=mode)
    player = Player(stage)
    player.x, player.y = seen
    npc = NPC(role, 'observer', 'study', [(350, 820)], difficulty=mode)
    npc.x, npc.y = start
    npc.set_patrol([('study', (350, 820), 2)])
    npc.perception_context = stage, player
    face(npc, player)
    assert npc.can_see(player)
    return stage, player, npc


for mode in ('normal', 'hard'):
    st, p, n = actors(mode)
    assert st.notice(n, p) is None and not n.brain.investigation.active
    p.held_item = 'knife'
    assert st.notice(n, p)
    assert n.brain.investigation.active == (mode == 'hard')
    n.brain.close()

# Moving to an unseen room must not change the stored sighting or NPC room.
st, p, n = actors()
p.held_item = 'knife';assert st.notice(n, p)
memory = n.brain.investigation.last_seen
st.current_room = 'hall';p.x, p.y = ROOMS['hall'].point(750, 870)
n.brain.tick(0, st, p)
assert n.brain.investigation.phase == 'last_seen'
assert n.brain.investigation.last_seen == memory
phases = set()
for _ in range(260):
    n.update(.05)
    phases.add(n.brain.investigation.phase)
    assert n.room == 'study'
    if not n.brain.investigation.active:break
assert 'searching' in phases and not n.brain.investigation.active
assert 'Patrol' in n.brain.snapshot()
n.brain.close()

# Rediscovery interrupts an already-running area search immediately.
st, p, n = actors()
p.held_item = 'knife';assert st.notice(n, p)
st.current_room = 'hall';p.x, p.y = ROOMS['hall'].point(750, 870)
for _ in range(100):
    n.update(.05)
    if n.brain.investigation.phase == 'searching':break
assert n.brain.investigation.phase == 'searching'
st.current_room = 'study'
p.x, p.y = next(q for q in points if 45 < hypot(q[0]-n.x, q[1]-n.y) < 70
               and clear_segment('study', (n.x, n.y), q))
face(n, p);n.brain.tick(.05, st, p)
assert n.brain.investigation.phase == 'tracking'
assert n.brain.investigation.last_seen == ('study', (p.x, p.y))
n.brain.close()

# Cover in the SAME room is also a loss of sight, not a live target update.
st, p, n = actors()
p.held_item = 'knife';assert st.notice(n, p)
hidden = next((q for q in points if 35 < hypot(q[0]-n.x, q[1]-n.y) < 200
               and not clear_segment('study', (n.x, n.y), q)), None)
assert hidden is not None
memory = n.brain.investigation.last_seen
p.x, p.y = hidden;n.brain.tick(0, st, p)
assert n.brain.investigation.phase == 'last_seen'
assert n.brain.investigation.last_seen == memory
p.x, p.y = seen;face(n, p);n.brain.tick(0, st, p)
assert n.brain.investigation.phase == 'tracking'
assert n.brain.investigation.last_seen == ('study', seen)
# A reappearance with the tool put down does not refresh pursuit memory.
p.held_item = None;n.brain.tick(0, st, p)
assert n.brain.investigation.phase == 'last_seen'
n.brain.close()

# Disabled NPCs and a new work assignment stop preparation investigation.
for role in ('athlete', 'it_expert', 'photographer'):
    st, p, n = actors(role=role)
    p.held_item = 'knife';assert st.notice(n, p)
    n.sleeping = True;n.brain.tick(.1, st, p)
    assert not n.brain.investigation.active
    n.sleeping = False;n.brain.begin_investigation('study', seen)
    n.set_patrol([('hall', (750, 870), 2)])
    assert not n.brain.investigation.active
    n.brain.close()

# Final-phase pursuit retains live cross-room tracking, including after a drop.
for robbery in (False, True):
    st, p, n = actors()
    p.held_item = 'knife';assert st.notice(n, p)
    if robbery:st.robbery_triggered = True
    else:st.jewel_taken = st.jewel_witnessed = True
    p.held_item = None
    chase = Pursuit();chase._add(n);chase.delay = 0
    st.current_room = 'hall';p.x, p.y = ROOMS['hall'].point(750, 870)
    n.brain.tick(0, st, p, chase)
    assert not n.brain.investigation.active
    assert n.brain.chase_destination[1] == 'hall'
    st.current_room = 'foyer';p.x, p.y = ROOMS['foyer'].point(233, 330)
    n.brain.tick(0, st, p, chase)
    assert n.brain.chase_destination[1] == 'foyer'
    assert chase.active and n.pursuing
    n.brain.close()

# Actual game update wiring and every investigation/reading modal pause memory.
gf.change_mode(pm);pm.dialogue.pages = []
n = pm.npcs[2];pm.stage.current_room = n.room
pm.player.x, pm.player.y = n.x + 30, n.y
pm.player.held_item = 'knife';face(n, pm.player)
# Use the same witness hook as the live update.
pm.stage.difficulty = 'hard';n.sensitivity['heightened'] = True
assert pm.stage.notice(n, pm.player)
for modal in ('dialogue', 'notebook', 'keypad', 'aftermath'):
    before = n.x, n.y, n.brain.investigation.memory_remaining
    if modal == 'dialogue':pm.dialogue.start((('test', 'paused'),))
    elif modal == 'notebook':pm.investigation.notebook = True
    elif modal == 'keypad':pm.input_code_mode = True
    else:pm.investigation.active = True
    gf.frame_time = .5;pm.update()
    assert before == (n.x, n.y, n.brain.investigation.memory_remaining)
    pm.dialogue.pages = [];pm.investigation.notebook = pm.input_code_mode = False
    pm.investigation.active = False
before = n.brain.investigation.memory_remaining
old_room = n.room
pm.stage.current_room = 'foyer';pm.player.x, pm.player.y = ROOMS['foyer'].point(233, 330)
gf.frame_time = .1;pm.update()
assert n.room == old_room and n.brain.investigation.phase in ('last_seen', 'searching')
assert n.brain.investigation.memory_remaining < before
gf.change_mode(pm)
assert all(not npc.brain.investigation.active for npc in pm.npcs)
print('PASS: hard contextual approach, lost room/cover, remembered-position search, reacquisition, expiry, task interruption, final continuous chase, modal pause and retry reset')
