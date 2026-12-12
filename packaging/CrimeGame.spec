# One-folder distribution: preserve the game's existing __file__ resource paths.
from pathlib import Path
from PyInstaller.utils.hooks import collect_all

root = Path(SPECPATH).parent
datas = [(str(root / 'assets'), 'assets'), (str(root / 'data'), 'data')]
binaries, hiddenimports = [], []
for package in ('pico2d', 'sdl2', 'sdl2dll', 'py_trees'):
    package_data, package_binaries, package_imports = collect_all(
        package, filter_submodules=lambda name: '.test' not in name)
    datas += package_data
    binaries += package_binaries
    hiddenimports += package_imports

a = Analysis([str(root / 'packaged_app.py')], pathex=[str(root)],
             binaries=binaries, datas=datas, hiddenimports=hiddenimports,
             runtime_hooks=[str(root / 'packaging' / 'runtime_sdl.py')],
             excludes=['tkinter', 'pytest', 'IPython', 'numpy', 'matplotlib'], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='CrimeGame',
          debug=False, strip=False, upx=False, console=False)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='CrimeGame')
