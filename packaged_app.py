"""Portable-build entry point; source development continues to use main.py."""
import os
import sys
import traceback
from pathlib import Path


def main():
    smoke = len(sys.argv) == 3 and sys.argv[1] == '--smoke-test'
    if smoke:
        log_path = Path(sys.argv[2]).resolve().with_suffix('.log')
    else:
        base = Path(os.environ.get('LOCALAPPDATA') or
                    os.environ.get('XDG_DATA_HOME') or Path.home() / '.local' / 'share')
        log_path = base / 'CrimeGame' / 'launch.log'
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log = log_path.open('w', encoding='utf-8', buffering=1)
    except OSError:
        log = open(os.devnull, 'w', encoding='utf-8')
    # Windowed Windows executables have no stdout/stderr by default.
    if sys.stdout is None:sys.stdout = log
    if sys.stderr is None:sys.stderr = log
    try:
        if smoke:
            from packaged_smoke import run
            run(Path(sys.argv[2]).resolve())
        else:
            import main as game
            game.game_framework.run(game.title_mode)
        return 0
    except Exception:
        traceback.print_exc(file=log)
        log.flush()
        if os.name == 'nt' and not smoke:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None,
                f'게임 실행 중 오류가 발생했습니다.\n오류 기록: {log_path}',
                'CrimeGame', 0x10)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
