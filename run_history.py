"""Persist completed failures until success; keep retries independent of stage resets."""
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path


def default_history_path():
    override = os.getenv('CRIMEGAME_HISTORY_PATH')
    if override:
        return Path(override)
    if os.name == 'nt':
        base = Path(os.getenv('LOCALAPPDATA') or Path.home())
    else:
        base = Path(os.getenv('XDG_STATE_HOME') or Path.home() / '.local' / 'state')
    return base / '2dgame-create' / 'attempt_history.json'


def duration_text(seconds):
    seconds = max(0, int(seconds))
    return f'{seconds // 60:02d}:{seconds % 60:02d}'


@dataclass(frozen=True)
class AttemptSummary:
    won: bool
    failures: int
    attempt: int
    seconds: float
    total_seconds: float
    saved: bool = True


class RunHistory:
    def __init__(self, path=None):
        self.path = Path(path) if path is not None else default_history_path()
        self.failures = 0
        self.total_seconds = 0.0
        self.series_complete = False
        self.active = False
        self.seconds = 0.0
        self._load()

    def _load(self):
        try:
            data = json.loads(self.path.read_text(encoding='utf-8'))
            failures = data['failures']
            total = float(data['total_seconds'])
            complete = data['series_complete']
            if (type(failures) is not int or failures < 0 or not math.isfinite(total)
                    or total < 0 or type(complete) is not bool):
                return
            self.failures, self.total_seconds, self.series_complete = failures, total, complete
        except (OSError, ValueError, TypeError, KeyError, OverflowError):
            pass  # A missing/unreadable record must never prevent playing.

    def _save(self):
        temporary = self.path.with_name(self.path.name + '.tmp')
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary.write_text(json.dumps({'version': 1, 'failures': self.failures,
                                            'total_seconds': self.total_seconds,
                                            'series_complete': self.series_complete}), encoding='utf-8')
            temporary.replace(self.path)
            return True
        except OSError:
            return False

    def start_attempt(self):
        if self.series_complete:
            self.failures, self.total_seconds, self.series_complete = 0, 0.0, False
        self.seconds = 0.0
        self.active = True
        self._save()

    def update(self, dt):
        if self.active and math.isfinite(dt) and dt > 0:
            self.seconds += dt

    def finish_attempt(self, won):
        if not self.active:
            return None  # Repeated end checks in one frame must not double-count.
        self.active = False
        attempt = self.failures + 1
        self.total_seconds += self.seconds
        self.series_complete = bool(won)
        if not won:
            self.failures += 1
        saved = self._save()
        return AttemptSummary(bool(won), self.failures, attempt, self.seconds, self.total_seconds, saved)


history = RunHistory()
