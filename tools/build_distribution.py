"""Build, self-test and ZIP the portable game on its target operating system."""
import argparse
import hashlib
import json
import os
import platform
import shutil
import struct
import subprocess
import sys
import sysconfig
import zipfile
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = ('pico2d', 'PySDL2', 'pysdl2-dll', 'Pillow', 'py_trees', 'pydot', 'pyparsing')


def licenses(destination):
    for name in (*PACKAGES, 'pyinstaller'):
        package = metadata.distribution(name)
        for entry in package.files or []:
            label = str(entry).lower()
            if ('..' in entry.parts or not
                    ('license' in label or 'copying' in label)):
                continue
            source = Path(package.locate_file(entry))
            if source.is_file():
                target = destination / name / str(entry)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
    for path in (Path(sys.base_prefix) / 'LICENSE.txt',
                 Path(sysconfig.get_path('stdlib')) / 'LICENSE.txt'):
        if path.is_file():
            shutil.copy2(path, destination / 'Python-LICENSE.txt')
            break


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'dist')
    args = parser.parse_args()
    if platform.system() not in ('Windows', 'Linux') or struct.calcsize('P') != 8:
        raise SystemExit('Build on 64-bit Windows. Linux is supported for bundle verification only.')
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean',
                    '--distpath', str(output), '--workpath', str(ROOT / 'build' / 'portable'),
                    str(ROOT / 'packaging' / 'CrimeGame.spec')], cwd=ROOT, check=True)
    bundle = output / 'CrimeGame'
    suffix = '.exe' if os.name == 'nt' else ''
    executable = bundle / ('CrimeGame' + suffix)
    assert executable.is_file(), executable
    resources = bundle / '_internal'
    for path in ('assets/fonts/CrimeGameUI.otf', 'assets/audio/calm.ogg',
                 'assets/audio/urgent.ogg', 'data/dialogue.json', 'data/world.json',
                 'data/game_settings.json', 'data/case_content.json'):
        assert (resources / path).is_file(), path
    if os.name == 'nt':
        dlls = {path.name.lower() for path in resources.rglob('*.dll')}
        required = {'sdl2.dll', 'sdl2_image.dll', 'sdl2_mixer.dll', 'sdl2_ttf.dll'}
        assert required <= dlls, f'Missing SDL libraries: {required - dlls}'
    try:
        commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT,
                                         stderr=subprocess.DEVNULL, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        commit = 'source ZIP (no Git metadata)'
    info = {'game': '만약 당신이 범죄자라면…', 'commit': commit,
            'platform': platform.system(), 'architecture': 'x64',
            'built_utc': datetime.now(timezone.utc).isoformat(),
            'python': platform.python_version(),
            'packages': {name: metadata.version(name) for name in PACKAGES}}
    (bundle / 'BUILD_INFO.json').write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding='utf-8')
    # Include the package notices and the asset notices from the source tree.
    licenses(bundle / 'THIRD_PARTY_LICENSES')
    readme = (ROOT / 'packaging' / 'PLAYER_README_ko.txt').read_text(encoding='utf-8')
    (bundle / '사용법.txt').write_text(readme, encoding='utf-8-sig')
    with TemporaryDirectory(prefix='crimegame-distribution-') as temporary:
        unrelated = Path(temporary) / '배포 실행 검사'
        unrelated.mkdir()
        report = unrelated / 'smoke.json'
        env = os.environ.copy()
        for name in ('PYTHONPATH', 'PYTHONHOME', 'PYSDL2_DLL_PATH'):
            env.pop(name, None)
        # The executable must load its own resources from a different working directory.
        completed = subprocess.run([str(executable), '--smoke-test', str(report)],
                                   cwd=unrelated, env=env, timeout=120)
        log = report.with_suffix('.log')
        if log.is_file():shutil.copy2(log, output / 'smoke-test.log')
        if completed.returncode:
            if log.is_file():print(log.read_text(encoding='utf-8'), file=sys.stderr)
            raise RuntimeError(f'Packaged game failed its smoke test; see {output / "smoke-test.log"}')
        result = json.loads(report.read_text(encoding='utf-8'))
        assert result['passed'] and result['frozen']
        (output / 'smoke-test.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    archive = output / f'CrimeGame-{platform.system()}-x64.zip'
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as zipped:
        for path in sorted(bundle.rglob('*')):
            if path.is_file():zipped.write(path, path.relative_to(output))
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix('.zip.sha256').write_text(f'{digest}  {archive.name}\n', encoding='ascii')
    print(f'PASS: frozen game, all 9 rooms, Korean font, both music tracks, keypad, camera menu and isolated save')
    print(f'Distribution: {archive}')


if __name__ == '__main__':
    main()
