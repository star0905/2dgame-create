"""Persistence, ranking rules and safe fallback without game/SDL dependencies."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))

with TemporaryDirectory() as temp:
    path = Path(temp) / 'records.json'
    os.environ['CRIMEGAME_RECORDS_PATH'] = str(path)
    from player_records import PlayerRecords, records
    assert records.game_overs == records.reconstructions == 0
    assert records.best_time('normal', 180) is None

    def result(won, seconds, **options):
        records.record_result(won, seconds, difficulty=options.pop('difficulty', 'normal'),
                              preparation_seconds=options.pop('preparation_seconds', 180), **options)

    result(False, 12)
    result(False, 8)
    result(True, 50, complete=True)
    result(True, 70, complete=True)
    result(True, 42.5, complete=True)
    result(True, 35, complete=True, difficulty='hard', preparation_seconds=60)
    result(True, 20, complete=True, preparation_seconds=60)
    before = path.read_bytes()
    result(True, 1, complete=False)  # Insufficient evidence cannot outrank reconstruction.
    result(False, 1, abandoned=True)
    result(True, 0, complete=True, abandoned=True)
    result(True, float('nan'), complete=True)
    result(True, -5, complete=True)
    assert path.read_bytes() == before
    assert records.game_overs == 2 and records.reconstructions == 5
    assert records.best_time('normal', 180) == 42.5
    assert records.best_time('hard', 60) == 35
    assert records.best_time('normal', 60) == 20
    assert records.best_time('hard', 180) is None
    reloaded = PlayerRecords(path)
    assert reloaded.game_overs == 2 and reloaded.reconstructions == 5
    assert reloaded.best_times == records.best_times
    subprocess.run([sys.executable, '-c',
                    "from player_records import records; from run_history import history; "
                    "assert records.game_overs == 2; assert records.best_time('normal', 180) == 42.5; "
                    "assert history.failures == 0 and history.total_seconds == 0"],
                   cwd=BASE, env=os.environ.copy(), check=True)
    print('PASS: restart persistence, fastest completed reconstruction, settings separation, no escape/withdrawal records, fresh case counter')

    for value in ('not json', '[]', '{"version":2}',
                  json.dumps({'version': 1, 'game_overs': -2, 'reconstructions': True,
                              'best_times': {'normal:180': -1, 'hard:60': float('nan'),
                                             'normal:300': True, 'bad:180': 4}})):
        path.write_text(value)
        damaged = PlayerRecords(path)
        assert damaged.game_overs == damaged.reconstructions == 0
        assert not damaged.best_times
        damaged.record_result(False, 10, difficulty='normal', preparation_seconds=180)
        assert PlayerRecords(path).game_overs == 1
    parent_file = Path(temp) / 'not-a-directory'
    parent_file.write_text('unchanged')
    unavailable = PlayerRecords(parent_file / 'records.json')
    unavailable.record_result(False, 10, difficulty='normal', preparation_seconds=180)
    assert unavailable.save_failed and unavailable.game_overs == 1
    assert parent_file.read_text() == 'unchanged'
    print('PASS: malformed/invalid record recovery and unwritable save keeps game running')
