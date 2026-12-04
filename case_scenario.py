"""One opening date per case; retries keep the same documents and safe code."""
from dataclasses import dataclass
from secrets import choice


@dataclass(frozen=True)
class CaseScenario:
    month: int = 11
    day: int = 25

    @property
    def code(self):
        return f'{self.month:02d}{self.day:02d}'

    @property
    def fields(self):
        return {'month': self.month, 'day': self.day}

    @classmethod
    def new(cls, previous_code=None):
        # All candidates are valid calendar dates, including February.
        dates = [cls(month, day) for month in range(1, 13) for day in range(1, 29)
                 if f'{month:02d}{day:02d}' != previous_code]
        return choice(dates)
