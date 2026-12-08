"""Collect case files, then inspect the aftermath of the current room."""
from math import hypot
from interaction import interaction_position
from aftermath import TRACES, DEDUCTIONS, draw_trace
from phase_feedback import alpha_blending
from game_data import load_json

from pico2d import draw_rectangle
from rooms import ROOMS
from sprite import ASSETS, SpriteAnimator, image_for
from ui import text
from case_scenario import CaseScenario

_CASE_DATA = load_json('case_content.json')
CASE_FILES = _CASE_DATA['case_files']
EVIDENCE = {
    room: (entry['label'], tuple(entry['point']), tuple(entry['lines']))
    for room, entry in _CASE_DATA['evidence'].items()
}
EVIDENCE_ICONS = {
    room: entry['icon'] for room, entry in _CASE_DATA['evidence'].items()
}
PUZZLE_RECORDS = {
    record_id: (entry['room'], entry['label'], tuple(entry['lines']))
    for record_id, entry in _CASE_DATA['puzzle_records'].items()
}
RECORD_PLACEMENTS = _CASE_DATA['record_placements']


class SceneRecord:
    def __init__(self, record_id, point, display_point, interaction_surface=None, records=None):
        self.record_id = record_id
        self.room, self.label, self.lines = (PUZZLE_RECORDS if records is None else records)[record_id]
        self.x, self.y = ROOMS[self.room].point(*point)
        self.display_x, self.display_y = ROOMS[self.room].point(*display_point)
        self.interaction_surface = (ROOMS[self.room].rect(interaction_surface)
                                    if interaction_surface is not None else None)
        self.visible = True

    def interaction_position(self, player_x, player_y):
        """A paper on a table can be read from any reachable table edge."""
        return interaction_position(self, player_x, player_y)

    def draw(self):
        x, y = int(self.display_x), int(self.display_y)
        draw_rectangle(x - 12, y, x + 12, y + 22, 215, 201, 167, filled=True)
        for offset in (6, 11, 16):
            draw_rectangle(x - 7, y + offset, x + 7, y + offset, 85, 70, 49)
        text(x - 7 * len(self.label), y + 40, self.label, 14, (255, 231, 177))


class CaseFile:
    def __init__(self, room, point):
        self.room = room
        self.x, self.y = ROOMS[room].point(*point)
        self.visible = True

    def draw(self):
        x, y = int(self.x), int(self.y)
        draw_rectangle(x - 13, y, x + 13, y + 24, 232, 216, 170, filled=True)
        for offset in (7, 13, 19):
            draw_rectangle(x - 8, y + offset, x + 7, y + offset, 89, 76, 58)
        text(x - 25, y + 43, '자료 ×1', 14, (255, 231, 160))


class Investigation:
    def __init__(self, case=None):
        self.case = case or CaseScenario()
        self.puzzle_records = {
            key: (room, label, tuple(line.format(**self.case.fields) for line in lines))
            for key, (room, label, lines) in PUZZLE_RECORDS.items()
        }
        self.files = [
            CaseFile(entry['room'], entry['point'])
            for entry in CASE_FILES
        ]
        self.documents = [
            SceneRecord(entry['record_id'], entry['point'], entry['display_point'],
                        interaction_surface=entry.get('interaction_surface'), records=self.puzzle_records)
            for entry in RECORD_PLACEMENTS
        ]
        self.records = {}
        self.charges = 0
        self.material_intro_seen = False
        self.unlocked = set()
        self.notes = {}
        self.trace_notes = {}
        self.selected_trace = {}
        self.service_hint_found = False
        self.last_inspected_kind = None
        self.active = False
        self.notebook = False
        self.note_page = 0
        self.detective = SpriteAnimator('detective')
        self.x = self.y = 0.0

    def collect_record(self, record_id):
        """Reading never consumes a charge, an item slot or the paper itself."""
        value = self.puzzle_records[record_id]
        self.records[record_id] = value
        return value

    def notebook_entries(self):
        entries = [('일반 기록', room, label, lines)
                   for room, label, lines in self.records.values()]
        entries += [('현장 조사', room, label, lines)
                    for room, (label, lines) in self.notes.items()]
        entries += [('이동 흔적', room, label, lines)
                    for room, (label, lines) in self.trace_notes.items()]
        for required, label, lines in DEDUCTIONS:
            if required <= self.notes.keys():
                entries.append(('재구성 추론', 'foyer', label, lines))
        return entries

    def open_scene(self, room_name, player):
        if room_name not in EVIDENCE:
            return '현재는 현장 조사를 시작할 수 없습니다.'
        if room_name not in self.unlocked:
            if self.charges == 0:
                return '현장 조사 자료가 필요합니다. 종이 묶음을 [E]로 주워 보세요.'
            self.charges -= 1
            self.unlocked.add(room_name)
        self.active = True
        self.x, self.y = player.x, player.y
        player.keys.clear()
        return '사건 이후 현장입니다. 흔적 가까이에서 [E]로 조사하세요.'

    def close(self, player):
        self.active = self.notebook = False
        player.keys.clear()

    def inspect(self, room_name):
        evidence = EVIDENCE[room_name]
        trace = TRACES[room_name]
        choices = []
        for kind, (label, point, lines) in (('evidence', evidence), ('trace', trace)):
            x, y = ROOMS[room_name].point(*point)
            choices.append((hypot(self.x - x, self.y - y), kind, label, lines))
        distance, kind, label, lines = min(choices)
        if distance > 80:
            return '흔적에 가까이 가서 [E]로 조사하세요.'
        self.last_inspected_kind = kind
        if kind == 'evidence':
            self.notes[room_name] = (label, lines)
        else:
            self.trace_notes[room_name] = (label, lines)
            if room_name in ('kitchen', 'study'):
                self.service_hint_found = True
        self.selected_trace[room_name] = (label, lines)
        return '흔적을 수첩에 기록했습니다. [N]으로 다시 볼 수 있습니다.'

    def draw_scene(self, room_name):
        room = ROOMS[room_name]
        # Keep the actual room/furniture visible so observations map back to play.
        with alpha_blending():
            draw_rectangle(20, 95, 940, 584, 51, 102, 143, 40, filled=True)
        draw_rectangle(20, 95, 940, 584, 92, 157, 186)
        draw_trace(room_name, room_name in self.trace_notes)
        label, point, lines = EVIDENCE[room_name]
        x, y = room.point(*point)
        icon = image_for(ASSETS / 'items' / f'{EVIDENCE_ICONS[room_name]}.png')
        icon.draw(x, y + 12, 35, 35)
        draw_rectangle(int(x - 17), int(y - 3), int(x + 17), int(y + 24),
                       154, 222, 243)
        text(int(x - 65), int(y + 46), label, 16, (183, 236, 255))
        self.detective.draw(self.x, self.y, 52, 74)

    def draw_scene_overlay(self, room_name):
        """Draw clue speech above map captions and the normal HUD."""
        if not self.active or room_name not in self.selected_trace:
            return
        _, lines = self.selected_trace[room_name]
        draw_rectangle(45, 112, 915, 227, 20, 32, 41, filled=True)
        for i, line in enumerate(lines):
            text(65, 200 - i * 35, line, 19, (223, 237, 245))

    def draw_notebook(self):
        draw_rectangle(65, 130, 895, 520, 35, 29, 26, filled=True)
        text(95, 480, '탐정 수첩', 27, (255, 228, 176))
        entries = self.notebook_entries()
        if entries:
            self.note_page %= len(entries)
            category, room, label, lines = entries[self.note_page]
            text(95, 440, category, 16, (207, 190, 160))
            text(95, 400, f'{ROOMS[room].label} · {label}', 23)
            for i, line in enumerate(lines):
                text(95, 350 - i * 40, line, 18)
            text(95, 230, f'{self.note_page + 1} / {len(entries)}   방향키로 넘기기', 17)
        else:
            text(95, 380, '아직 조사한 흔적이 없습니다.', 21)
        text(95, 170, 'N / Esc 닫기', 18)
