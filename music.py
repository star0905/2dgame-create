"""One looping score at a time; short nonblocking fades between game phases."""
import pico2d
import game_settings
from sprite import ASSETS


class MusicBus:
    def __init__(self):
        self.cache = {}
        self.current = None
        self.target = None
        self.level = 0.0
        self.available = True

    def select(self, name, immediate=False):
        self.target = name
        if immediate:
            self.stop()
            self.target = name
            self._start(name)
            self.level = 1.0
            self.apply_volume()

    def _start(self, name):
        if not self.available:
            return
        loader = getattr(pico2d, 'load_music', None)
        if loader is None:
            return  # Logic-only tests and installations without an audio backend.
        try:
            if name not in self.cache:
                self.cache[name] = loader(str(ASSETS / 'audio' / (name + '.ogg')))
            self.cache[name].set_volume(0)
            self.cache[name].repeat_play()
            self.current = name
        except (OSError, RuntimeError):
            self.available = False  # Gameplay/visual cues remain usable without a device.

    def update(self, dt):
        if self.current != self.target:
            self.level = max(0.0, self.level - max(0, dt) / .3)
            self.apply_volume()
            if self.level == 0:
                if self.current:
                    self.cache[self.current].stop()
                self.current = None
                if self.target:
                    self._start(self.target)
        else:
            self.level = min(1.0, self.level + max(0, dt) / .45)
        self.apply_volume()

    def apply_volume(self):
        if self.current:
            volume = 0 if game_settings.music_muted else round(game_settings.music_volume * self.level)
            self.cache[self.current].set_volume(volume)

    def stop(self):
        if self.current:
            self.cache[self.current].stop()
        self.current = self.target = None
        self.level = 0.0

    def shutdown(self):
        self.stop()
        self.cache.clear()

    def handle_key(self, key):
        if key == ord('m'):
            game_settings.music_muted = not game_settings.music_muted
        elif key in (ord('-'), ord('='), ord('+')):
            delta = -8 if key == ord('-') else 8
            game_settings.music_volume = max(0, min(128, game_settings.music_volume + delta))
        else:
            return False
        self.apply_volume()
        return True


music = MusicBus()
