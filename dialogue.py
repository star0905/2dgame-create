"""Speaker-labelled scenes shared by reconstruction and investigation."""
import textwrap
from pico2d import draw_rectangle
from game_data import load_json
from ui import text

_DIALOGUE_DATA = load_json('dialogue.json')


def scene(name, **values):
    """Read editable speaker/text pairs and substitute only supplied scene fields."""
    return tuple((speaker, speech.format(**values))
                 for speaker, speech in _DIALOGUE_DATA[name])


def _dialogue(name):
    return scene(name)


WELCOME = _dialogue('WELCOME')
ATHLETE_REQUEST = _dialogue('ATHLETE_REQUEST')
ATHLETE_DRINK = _dialogue('ATHLETE_DRINK')
ATHLETE_SLEEP = _dialogue('ATHLETE_SLEEP')
ATHLETE_TESTIMONY = _dialogue('ATHLETE_TESTIMONY')
SECURITY = _dialogue('SECURITY')


class Dialogue:
    def __init__(self):
        self.pages = []
        self.index = 0

    @property
    def active(self):
        return self.index < len(self.pages)

    def start(self, lines):
        self.pages = []
        for speaker, speech in lines:
            wrapped = textwrap.wrap(speech, width=37)
            for offset in range(0, len(wrapped), 3):
                self.pages.append((speaker, wrapped[offset:offset + 3]))
        self.index = 0

    def advance(self):
        self.index += 1

    def draw(self):
        speaker, lines = self.pages[self.index]
        draw_rectangle(30, 115, 930, 320, 26, 22, 24, filled=True)
        draw_rectangle(30, 115, 930, 320, 168, 127, 81)
        text(54, 290, speaker, 23, (255, 220, 158))
        for number, line in enumerate(lines):
            text(54, 245 - number * 33, line, 21, (250, 244, 232))
        text(54, 145, 'Enter / Space / E 다음', 16, (209, 194, 176))
