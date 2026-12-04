"""Match collected observations to actions that actually happened this attempt."""
from dataclasses import dataclass
from game_data import load_json

_TEXT = load_json('case_content.json')['reconstruction']


@dataclass(frozen=True)
class ReconstructionReport:
    route: str
    steps: tuple
    ending: str

    @property
    def supported(self):
        return sum(verified for _, verified, _ in self.steps)

    @property
    def complete(self):
        return bool(self.steps) and self.supported == len(self.steps)

    @property
    def label(self):
        state = '근거 충분' if self.complete else '추가 확인 필요'
        return f'{self.route} · 근거 확인 {self.supported}/{len(self.steps)} · {state}'


def build_report(stage, investigation):
    steps = []

    def add(key, verified):
        entry = _TEXT[key]
        detail = entry['supported'].format(**stage.case.fields) if verified else _TEXT['missing']
        steps.append((entry['label'], bool(verified), detail))

    if stage.robbery_triggered:
        route, ending = '강도 재현', _TEXT['ending_robbery']
        add('knife', 'kitchen' in investigation.notes)
    else:
        route = '잠입 후 발각' if stage.jewel_witnessed else '완전범죄 재현'
        ending = _TEXT['ending_exposed' if stage.jewel_witnessed else 'ending_code']
        add('code', {'event_month', 'entry_day', 'opening_plaque'} <= investigation.records.keys())
    if stage.athlete_unavailable:
        add('sedative', bool({'study', 'hall'} & investigation.notes.keys()))
    if stage.service_used:
        add('service', {'delivery_memo', 'service_key'} <= investigation.records.keys() or
            bool({'kitchen', 'service', 'study'} & investigation.trace_notes.keys()))
    if stage.camera_disabled_used:
        add('camera', 'camera_maintenance' in investigation.records or
            'security_room' in investigation.notes or 'security_room' in investigation.trace_notes)
    add('exit', 'foyer' in investigation.notes or 'foyer' in investigation.trace_notes)
    complete = all(verified for _, verified, _ in steps)
    ending += ' ' + _TEXT['complete' if complete else 'partial']
    return ReconstructionReport(route, tuple(steps), ending)
