"""Prefer the bundled SDL binaries before importing pico2d/PySDL2."""
import os
import sys
from pathlib import Path

if getattr(sys, 'frozen', False):
    base = Path(sys._MEIPASS)
    candidates = [base / 'sdl2dll' / 'dll', base / 'sdl2dll', base]
    directories = [str(path) for path in candidates if path.is_dir()]
    # PySDL2 0.9.17 treats this variable as one directory, not a path list.
    os.environ['PYSDL2_DLL_PATH'] = directories[0]
    if os.name == 'nt' and hasattr(os, 'add_dll_directory'):
        # Keep handles alive for the lifetime of this Python process.
        sys._crimegame_dll_handles = [os.add_dll_directory(path) for path in directories]
