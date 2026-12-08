"""Count game overs only within the current attempt series/process."""
from dataclasses import dataclass
import math
from case_scenario import CaseScenario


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


class RunHistory:
    def __init__(self):
        self.reset()

    def reset(self):
        case = getattr(self, 'case', None)
        self.previous_code = case.code if case else getattr(self, 'previous_code', None)
        self.case = None
        self.failures = 0
        self.total_seconds = 0.0
        self.active = False
        self.seconds = 0.0

    def start_attempt(self):
        if self.case is None:
            self.case = CaseScenario.new(self.previous_code)
        self.seconds = 0.0
        self.active = True

    def update(self, dt):
        if self.active and math.isfinite(dt) and dt > 0:
            self.seconds += dt

    def finish_attempt(self, won, *, abandoned=False):
        if not self.active:
            return None
        if abandoned:
            self.reset()
            return None  # A withdrawal ending has neither a score nor statistics.
        self.active = False
        attempt = self.failures + 1
        self.total_seconds += self.seconds
        if not won:
            self.failures += 1
        summary = AttemptSummary(bool(won), self.failures, attempt, self.seconds, self.total_seconds)
        if won:
            self.reset()  # The immutable result retains N while the next series starts at 1.
        return summary


history = RunHistory()
