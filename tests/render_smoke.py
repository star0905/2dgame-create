"""Run the real pico2d/SDL renderer without a desktop; optionally save frames."""
import os,sys,ctypes
from pathlib import Path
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
play_mode.finish();p.close_canvas()
print('PASS: real SDL rendered all 9 rooms: closed/open/urgent, with calm and urgent OGG playback')

frames.cleanup()
