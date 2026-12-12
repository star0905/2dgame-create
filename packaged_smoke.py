"""Run inside the actual executable, without requiring a desktop or user save."""
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def run(report_path):
    os.environ.update(SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy',
                      SDL_RENDER_DRIVER='software')
    with TemporaryDirectory(prefix='crimegame-smoke-records-') as saved:
        os.environ['CRIMEGAME_RECORDS_PATH'] = str(Path(saved) / 'records.json')
        import pico2d as p
        import sdl2
        from sdl2.sdlmixer import Mix_PlayingMusic
        import game_framework as gf
        import title_mode, intro_mode, play_mode as pm
        from rooms import ROOMS
        from sprite import ASSETS
        from ui import _font_path, text_width
        from music import music
        from types import SimpleNamespace
        root = Path(__file__).resolve().parent
        for name in ('dialogue', 'world', 'game_settings', 'case_content'):
            json.loads((root / 'data' / (name + '.json')).read_text(encoding='utf-8'))
        assert Path(_font_path()).is_relative_to(ASSETS / 'fonts')
        assert text_width('한글 숫자 0123456789 ← → × …') > 0
        p.open_canvas(960, 640)
        assert p.open_canvas.__globals__['renderer'], sdl2.SDL_GetError()
        try:
            gf.change_mode(title_mode);title_mode.draw()
            event = SimpleNamespace(type=p.SDL_KEYDOWN, key=sdl2.SDLK_RETURN)
            title_mode.get_events = lambda: [event]
            title_mode.handle_events()
            assert gf.current_mode is intro_mode
            while gf.current_mode is intro_mode:
                intro_mode.draw()
                intro_mode.get_events = lambda: [event]
                intro_mode.handle_events()
            assert gf.current_mode is pm
            pm.dialogue.pages = []
            assert music.available and music.current == 'calm' and Mix_PlayingMusic() == 1
            for name, room in ROOMS.items():
                pm.stage.current_room = name
                left, top, right, bottom = room.floor
                pm.player.x, pm.player.y = room.point((left + right) / 2, bottom - 35)
                pm.draw()
            pm.stage.current_room = 'foyer'
            pm.investigation.charges = 1
            pm.investigation.open_scene('foyer', pm.player);pm.draw()
            pm.investigation.close(pm.player)
            pm.stage.photographer_introduced = True
            pm.stage.observed_cameras.update(('hall', 'service', 'security_lobby'))
            pm._interact_npc(pm.npcs[4])
            assert len(pm.camera_choices) == 3
            pm.draw();pm._choose_camera('service');pm.draw()
            pm.dialogue.pages = []
            pm.stage.current_room = 'vault'
            pm._interact_prop(next(prop for prop in pm.props if prop.name == 'safe'))
            pm.draw();pm.dialogue.pages = [];pm.draw()
            pm.input_code_mode = False
            # Exercise the new modal and its reset in the actual frozen binary.
            pm._open_pause();pm.pause_menu.selected = 1;pm.draw()
            before = pm.stage.preparation_remaining, pm.history.seconds
            gf.frame_time = 10;pm.update()
            assert before == (pm.stage.preparation_remaining, pm.history.seconds)
            pm._apply_pause_action('restart')
            assert gf.current_mode is intro_mode and pm.history.case is None
            while gf.current_mode is intro_mode:
                intro_mode.get_events = lambda: [event]
                intro_mode.handle_events()
            assert gf.current_mode is pm and pm.history.failures == 0
            assert not pm.investigation.records and pm.player.held_item is None
            pm.dialogue.pages = []
            music.select('urgent', immediate=True)
            assert music.available and music.current == 'urgent' and Mix_PlayingMusic() == 1
            pm.records.record_result(False, 1, difficulty='normal', preparation_seconds=180)
            assert Path(os.environ['CRIMEGAME_RECORDS_PATH']).is_file()
            result = {'passed': True, 'frozen': bool(getattr(sys, 'frozen', False)),
                      'rooms_rendered': len(ROOMS), 'bundled_font': True,
                      'audio': ['calm', 'urgent'], 'json_files': 4,
                      'camera_choice': True, 'safe_keypad': True, 'save_write': True,
                      'pause_menu': True, 'fresh_case_reset': True}
            report_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        finally:
            if gf.current_mode:gf.current_mode.finish()
            music.shutdown()
            p.close_canvas()
