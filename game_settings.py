"""Session settings selected before the detective briefing."""
from game_data import load_json


_SETTINGS = load_json('game_settings.json')
PRESETS = _SETTINGS['presets']
LABELS = _SETTINGS['labels']
MIN_PREPARATION = _SETTINGS['min_preparation']
MAX_PREPARATION = _SETTINGS['max_preparation']
TIME_STEP = _SETTINGS['time_step']
DESCRIPTIONS = _SETTINGS['difficulty_descriptions']

difficulty = 'normal'
preparation_seconds = PRESETS[difficulty]


def npc_sensitivity(character, name='normal'):
    """Return a fresh profile so each game/NPC keeps its selected difficulty."""
    mode = _SETTINGS['npc_sensitivity'][name]
    return {**mode['default'], **mode['types'].get(character, {})}


def select_difficulty(name):
    global difficulty, preparation_seconds
    difficulty = name
    preparation_seconds = PRESETS[name]


def adjust_time(direction):
    global preparation_seconds
    preparation_seconds = max(MIN_PREPARATION,
                              min(MAX_PREPARATION, preparation_seconds + direction * TIME_STEP))


def clock(seconds):
    rounded = max(0, int(seconds + 0.999999))
    return f'{rounded // 60:02d}:{rounded % 60:02d}'

# pico2d/SDL_mixer volume range: 0..128. Kept across retries within a session.
music_volume = 56
music_muted = False
