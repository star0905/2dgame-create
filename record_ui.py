"""The same lifetime record labels on the title and result screens."""
import game_settings
from player_records import records
from run_history import duration_text
from ui import text


def draw_records(x, y, difficulty, preparation_seconds):
    text(x, y, f'전체 게임 오버 {records.game_overs}회 · 재현 성공 {records.reconstructions}회',
         18, (255, 224, 171))
    best = records.best_time(difficulty, preparation_seconds)
    value = duration_text(best) if best is not None else '기록 없음'
    text(x, y - 28,
         f'{game_settings.LABELS[difficulty]} · 준비 {duration_text(preparation_seconds)} · 최단 재현 {value}',
         17, (211, 207, 192))
    if records.save_failed:
        text(x, y - 49, '기록 저장 실패 · 이번 실행에서만 유지됩니다.', 14, (244, 187, 130))
