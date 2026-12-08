"""Run the real pico2d/SDL renderer without a desktop; optionally save frames."""
import os,sys,ctypes
from pathlib import Path
from tempfile import TemporaryDirectory
_record_storage = TemporaryDirectory(prefix='crimegame-render-records-')
os.environ['CRIMEGAME_RECORDS_PATH'] = str(Path(_record_storage.name) / 'records.json')
os.environ['SDL_VIDEODRIVER']='dummy'
os.environ['SDL_AUDIODRIVER']='dummy'
os.environ['SDL_RENDER_DRIVER']='software'
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import pico2d as p
from sdl2 import SDL_RenderReadPixels,SDL_PIXELFORMAT_ABGR8888,SDL_GetError
from PIL import Image
p.open_canvas(960,640)
renderer=p.open_canvas.__globals__['renderer']
assert renderer,SDL_GetError()
import play_mode
from rooms import ROOMS
play_mode.init();play_mode.dialogue.pages=[]
import argparse
from tempfile import TemporaryDirectory
parser=argparse.ArgumentParser()
parser.add_argument('--output', type=Path, help='Optional directory for rendered PNG frames')
args=parser.parse_args()
frames=TemporaryDirectory(prefix='crimegame-render-')
out=args.output or Path(frames.name)
out.mkdir(parents=True,exist_ok=True)
from music import music
from sdl2.sdlmixer import Mix_PlayingMusic
assert Mix_PlayingMusic() == 1
assert music.current == 'calm' and music.available
for state in ('closed', 'open', 'urgent'):
 play_mode.stage.service_discovered = state != 'closed'
 if state == 'urgent':
  play_mode.stage.finish_preparation()
  for _ in range(20): play_mode.ambience.update(.05, play_mode.stage)
  assert music.current == 'urgent' and music.available
  assert Mix_PlayingMusic() == 1 and music.cache['urgent'].get_volume() > 0
 for name,room in ROOMS.items():
  play_mode.stage.current_room=name
  left,top,right,bottom=room.floor
  play_mode.player.x,play_mode.player.y=room.point((left+right)/2,bottom-35)
  play_mode.draw()
  pixels=(ctypes.c_ubyte*(960*640*4))()
  result=SDL_RenderReadPixels(renderer,None,SDL_PIXELFORMAT_ABGR8888,pixels,960*4)
  assert result==0,SDL_GetError()
  im=Image.frombytes('RGBA',(960,640),bytes(pixels))
  assert im.getbbox()
  im.save(out/(name+'_'+state+'.png'))
# Render the spatial aftermath in every room with reconstructed footprints.
from aftermath import TRACES
for name, (_, point, _) in TRACES.items():
 play_mode.stage.current_room = name
 case = play_mode.investigation
 case.active = True
 case.x, case.y = ROOMS[name].point(*point)
 case.inspect(name)
 play_mode.draw()
 pixels = (ctypes.c_ubyte*(960*640*4))()
 assert SDL_RenderReadPixels(renderer,None,SDL_PIXELFORMAT_ABGR8888,pixels,960*4) == 0
 Image.frombytes('RGBA',(960,640),bytes(pixels)).save(out/(name+'_aftermath.png'))
case.active = False
# Render the actual unprepared robbery countdown and live status bar.
play_mode.finish()
play_mode.init()
play_mode.dialogue.pages = []
play_mode.stage.current_room = 'vault'
play_mode.stage.finish_preparation()
play_mode.stage.robbery_outcome()
play_mode.pursuit.start(play_mode.stage, play_mode.npcs)
play_mode.ambience.sync(play_mode.stage)
play_mode.draw()
pixels = (ctypes.c_ubyte*(960*640*4))()
assert SDL_RenderReadPixels(renderer,None,SDL_PIXELFORMAT_ABGR8888,pixels,960*4) == 0
Image.frombytes('RGBA',(960,640),bytes(pixels)).save(out/'robbery_countdown.png')
# Observe the actual initial HUD and progressive disclosure in real SDL frames.
play_mode.finish()
play_mode.init()
play_mode.dialogue.pages = []
assert not play_mode.stage.observed_npcs and not play_mode.stage.observed_devices
for name in ('foyer', 'hall', 'banquet', 'vault'):
 play_mode.stage.current_room = name
 play_mode.draw()
 pixels = (ctypes.c_ubyte*(960*640*4))()
 assert SDL_RenderReadPixels(renderer,None,SDL_PIXELFORMAT_ABGR8888,pixels,960*4) == 0
 Image.frombytes('RGBA',(960,640),bytes(pixels)).save(out/(name+'_discovery.png'))
 if name == 'foyer':
  assert not play_mode._known_status_entries()
 elif name == 'hall':
  assert 'athlete' in play_mode.stage.observed_npcs
  assert 'photographer' not in play_mode.stage.observed_npcs
 elif name == 'banquet':
  assert 'photographer' in play_mode.stage.observed_npcs
  assert 'alarm' not in play_mode.stage.observed_devices
 else:
  assert 'alarm' in play_mode.stage.observed_devices
# Check the athlete's real before/after disappearance and a success summary frame.
play_mode.finish()
play_mode.init()
play_mode.dialogue.pages = []
athlete = play_mode.npcs[1]
play_mode.stage.current_room = athlete.room
play_mode.player.x, play_mode.player.y = athlete.x + 75, athlete.y
for state in ('before_sleep', 'after_sleep'):
 if state == 'after_sleep':
  play_mode.player.held_item = 'sleeping_coffee'
  play_mode._interact_npc(athlete)
  play_mode.dialogue.pages = []
  assert not athlete.visible
 play_mode.draw()
 pixels = (ctypes.c_ubyte*(960*640*4))()
 assert SDL_RenderReadPixels(renderer,None,SDL_PIXELFORMAT_ABGR8888,pixels,960*4) == 0
 Image.frombytes('RGBA',(960,640),bytes(pixels)).save(out/(state+'.png'))
from run_history import RunHistory
import result_mode
example = RunHistory()
for won, seconds in ((False,35),(False,20),(True,42)):
 example.start_attempt()
 example.update(seconds)
 summary = example.finish_attempt(won)
assert summary.attempt == 3 and summary.failures == 2
result_mode.configure(True, '범인은 주인을 위협해 금고를 열게 한 뒤, 보석을 챙겨 뒤쫓는 사람들을 피해 현관으로 빠져나갔을 겁니다.', summary=summary)
result_mode.draw()
pixels = (ctypes.c_ubyte*(960*640*4))()
assert SDL_RenderReadPixels(renderer,None,SDL_PIXELFORMAT_ABGR8888,pixels,960*4) == 0
Image.frombytes('RGBA',(960,640),bytes(pixels)).save(out/'success_attempt_summary.png')
# No count, success phrase or time block is drawn in the withdrawal ending.
result_mode.configure(False, '만약 범인에게 이럴 용기가 있었더라면 좋았을 텐데.', abandoned=True, summary=summary)
assert result_mode.run_summary is None
result_mode.draw()
pixels = (ctypes.c_ubyte*(960*640*4))()
assert SDL_RenderReadPixels(renderer,None,SDL_PIXELFORMAT_ABGR8888,pixels,960*4) == 0
Image.frombytes('RGBA',(960,640),bytes(pixels)).save(out/'withdrawal_no_summary.png')
# Actual SDL glyph coverage and visible-ink alignment, including input slots.
from ui import font, _font_path
from safe_keypad import draw_keypad, BUTTONS
from sdl2.sdlttf import TTF_GlyphIsProvided32
face = font(26).font
for value in list(range(0xac00, 0xd7a4)) + list(map(ord, '0123456789↑↓←→●×…·')):
 assert TTF_GlyphIsProvided32(face, value), hex(value)
p.clear_canvas()
draw_keypad('4826', '암호가 맞지 않습니다. 다시 확인하세요.')
pixels = (ctypes.c_ubyte*(960*640*4))()
assert SDL_RenderReadPixels(renderer,None,SDL_PIXELFORMAT_ABGR8888,pixels,960*4) == 0
keypad_image = Image.frombytes('RGBA',(960,640),bytes(pixels))
keypad_image.save(out/'keypad_alignment.png')
for box in [v for k,v in BUTTONS.items() if k != 'close'] + [(x,430,x+56,478) for x in (321,382,494,555)]:
 left,bottom,right,top = box
 crop = keypad_image.crop((left+4,640-top+4,right-4,640-bottom-4))
 ink = Image.new('1', crop.size)
 ink.putdata([r > 200 and g > 160 and b > 100 for r,g,b,a in crop.getdata()])
 bounds = ink.getbbox()
 assert bounds, box
 cx,cy = (bounds[0]+bounds[2])/2, (bounds[1]+bounds[3])/2
 assert abs(cx-crop.width/2) <= 2 and abs(cy-crop.height/2) <= 2, (box,bounds,crop.size)
print('PASS: SDL provides all 11172 Hangul syllables and UI symbols; keypad ink centred within 2 pixels')
# Both mode descriptions and hard NPC labels must fit with the actual font.
import game_settings, title_mode
from ui import text_width
for mode in ('normal', 'hard'):
 game_settings.select_difficulty(mode)
 title_mode.init()
 assert text_width(game_settings.DESCRIPTIONS[mode],17) <= 553
 title_mode.draw()
 pixels = (ctypes.c_ubyte*(960*640*4))()
 assert SDL_RenderReadPixels(renderer,None,SDL_PIXELFORMAT_ABGR8888,pixels,960*4) == 0
 Image.frombytes('RGBA',(960,640),bytes(pixels)).save(out/('title_'+mode+'.png'))
play_mode.finish()
play_mode.init()
play_mode.dialogue.pages = []
for role in ('athlete', 'it_expert', 'photographer'):
 actor = next(n for n in play_mode.npcs if n.character == role)
 assert actor.difficulty == 'hard' and actor.sensitivity['heightened']
 play_mode.stage.current_room = actor.room
 play_mode.draw()
 pixels = (ctypes.c_ubyte*(960*640*4))()
 assert SDL_RenderReadPixels(renderer,None,SDL_PIXELFORMAT_ABGR8888,pixels,960*4) == 0
 Image.frombytes('RGBA',(960,640),bytes(pixels)).save(out/('hard_'+role+'.png'))
print('PASS: real SDL renders both difficulty descriptions and all three hard NPC types')
# Render actual evidence grades and the second page with the bundled Korean font.
from reconstruction import build_report
from investigation import Investigation
from stage import Stage
from case_scenario import CaseScenario
from aftermath import TRACES
st = Stage(case=CaseScenario(3, 7))
case = Investigation(st.case)
def save_result(name, report):
 result_mode.configure(True, report.ending, summary=summary, report=report)
 result_mode.draw()
 pixels = (ctypes.c_ubyte*(960*640*4))()
 assert SDL_RenderReadPixels(renderer,None,SDL_PIXELFORMAT_ABGR8888,pixels,960*4) == 0
 Image.frombytes('RGBA',(960,640),bytes(pixels)).save(out/(name+'.png'))
save_result('evidence_missing', build_report(st, case))
for record in ('event_month','entry_day','opening_plaque','delivery_memo','service_key','camera_maintenance'):
 case.collect_record(record)
for room in ('foyer','kitchen','hall'):
 case.notes[room] = ('조사', ())
save_result('evidence_code_complete', build_report(st, case))
st.jewel_witnessed = True
save_result('evidence_exposed_code', build_report(st, case))
st.robbery_triggered = st.athlete_unavailable = st.service_used = st.camera_disabled_used = True
report = build_report(st, case)
assert report.complete and len(report.steps) == 5
save_result('evidence_robbery_complete', report)
result_mode.show_evidence = True
for page in (0,1):
 result_mode.evidence_page = page
 result_mode.draw()
 pixels = (ctypes.c_ubyte*(960*640*4))()
 assert SDL_RenderReadPixels(renderer,None,SDL_PIXELFORMAT_ABGR8888,pixels,960*4) == 0
 Image.frombytes('RGBA',(960,640),bytes(pixels)).save(out/f'evidence_page_{page+1}.png')
print('PASS: evidence/action result grades, witnessed-code ending and two-page proof report render in SDL')
play_mode.finish()
play_mode.init()
play_mode.dialogue.pages = []
packet = play_mode.investigation.files[0]
play_mode.player.x, play_mode.player.y = packet.x, packet.y
play_mode.interact()
assert play_mode.dialogue.active
page = 0
while play_mode.dialogue.active:
 play_mode.draw()
 pixels = (ctypes.c_ubyte*(960*640*4))()
 assert SDL_RenderReadPixels(renderer,None,SDL_PIXELFORMAT_ABGR8888,pixels,960*4) == 0
 Image.frombytes('RGBA',(960,640),bytes(pixels)).save(out/f'material_intro_{page+1}.png')
 page += 1
 play_mode.dialogue.advance()
assert page == 2
print('PASS: first material pickup guide renders both pages in real SDL')
from player_records import records
records.record_result(False, 12, difficulty='normal', preparation_seconds=180)
records.record_result(True, 82, difficulty='normal', preparation_seconds=180, complete=True)
records.record_result(True, 57, difficulty='hard', preparation_seconds=60, complete=True)
def save_records_frame(name):
 pixels = (ctypes.c_ubyte*(960*640*4))()
 assert SDL_RenderReadPixels(renderer,None,SDL_PIXELFORMAT_ABGR8888,pixels,960*4) == 0
 Image.frombytes('RGBA',(960,640),bytes(pixels)).save(out/(name+'.png'))
for difficulty in ('normal', 'hard'):
 game_settings.select_difficulty(difficulty)
 title_mode.init()
 title_mode.draw()
 save_records_frame('records_title_' + difficulty)
game_settings.adjust_time(1)
title_mode.draw()
save_records_frame('records_title_no_best')
failed_attempt = RunHistory()
failed_attempt.start_attempt()
failed_attempt.update(22)
failure_summary = failed_attempt.finish_attempt(False)
result_mode.configure(False, result_mode.SUSPICION_FAILURE, summary=failure_summary,
                      record_context=('hard', 60))
result_mode.draw()
save_records_frame('records_game_over')
records.save_failed = True
result_mode.draw()
save_records_frame('records_save_warning')
records.save_failed = False
print('PASS: lifetime counters, both difficulty bests, empty records, game over and save warning render in SDL')
play_mode.finish();p.close_canvas()
print('PASS: real SDL rendered all 9 rooms: closed/open/urgent, plus spatial aftermath, robbery countdown and OGG playback')

frames.cleanup()
