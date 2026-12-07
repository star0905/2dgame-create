"""Local lifetime records, separate from the current case's retry counter."""
import json
import math
import os
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile


def records_path():
    override = os.environ.get('CRIMEGAME_RECORDS_PATH')
    if override:
        return Path(override)
    if os.name == 'nt':
        base = Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData' / 'Local')
    elif sys.platform == 'darwin':
        base = Path.home() / 'Library' / 'Application Support'
    else:
        base = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local' / 'share')
    return base / 'CrimeGame' / 'player_records.json'


def _count(value):
    return value if type(value) is int and value >= 0 else 0


def _seconds(value):
    return (type(value) in (int, float) and math.isfinite(value) and value >= 0)


def _key(difficulty, preparation_seconds):
    return f'{difficulty}:{int(preparation_seconds)}'


class PlayerRecords:
    def __init__(self, path=None):
        self.path = Path(path) if path is not None else records_path()
        self.game_overs = 0
        self.reconstructions = 0
        self.best_times = {}
        self.save_failed = False
        try:
            data = json.loads(self.path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return
        if not isinstance(data, dict) or data.get('version') != 1:
            return
        self.game_overs = _count(data.get('game_overs'))
        self.reconstructions = _count(data.get('reconstructions'))
        best_times = data.get('best_times', {})
        if isinstance(best_times, dict):
            for key, seconds in best_times.items():
                parts = key.split(':')
                if (len(parts) == 2 and parts[0] in ('normal', 'hard')
                        and parts[1].isdigit() and 30 <= int(parts[1]) <= 300
                        and _seconds(seconds)):
                    self.best_times[key] = seconds

    def best_time(self, difficulty, preparation_seconds):
        return self.best_times.get(_key(difficulty, preparation_seconds))

    def record_result(self, won, seconds, *, difficulty, preparation_seconds,
                      complete=False, abandoned=False):
        if abandoned:
            return
        if not won:
            self.game_overs += 1
        elif complete and _seconds(seconds):
            self.reconstructions += 1
            key = _key(difficulty, preparation_seconds)
            self.best_times[key] = min(self.best_times.get(key, seconds), seconds)
        else:
            return  # An escape without sufficient evidence is not a best reconstruction.
        self.save()

    def save(self):
        temporary = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(mode='w', encoding='utf-8',
                                    dir=self.path.parent, delete=False) as output:
                temporary = Path(output.name)
                json.dump({'version': 1, 'game_overs': self.game_overs,
                           'reconstructions': self.reconstructions,
                           'best_times': self.best_times}, output, ensure_ascii=False)
            temporary.replace(self.path)
            self.save_failed = False
        except OSError:
            self.save_failed = True
        finally:
            if temporary is not None and temporary.exists():
                try:
                    temporary.unlink()
                except OSError:
                    pass


records = PlayerRecords()
