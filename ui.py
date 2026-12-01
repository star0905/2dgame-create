"""Shared UTF-8 text, measurement and alignment using a bundled Korean font."""
from functools import lru_cache
from math import ceil
from pathlib import Path
from unicodedata import normalize
from PIL import ImageFont
from pico2d import load_font

_cache = {}
_CANDIDATES = [
    str(Path(__file__).resolve().parent / "assets/fonts/CrimeGameUI.otf"),
    r'C:\Windows\Fonts\malgun.ttf',
    r'C:\Windows\Fonts\gulim.ttc',
    '/usr/share/fonts/truetype/nanum/NanumGothic.ttf',
    '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
]


@lru_cache(None)
def _font_path():
    path = next((p for p in _CANDIDATES if Path(p).exists()), None)
    if path is None:
        raise RuntimeError('한글 글꼴을 찾지 못했습니다. ui.py의 _CANDIDATES를 수정하세요.')
    return path


def font(size=18):
    if size not in _cache:
        _cache[size] = load_font(_font_path(), size)
    return _cache[size]


@lru_cache(maxsize=32)
def _measurement_font(size):
    return ImageFont.truetype(_font_path(), size)


def text_width(string, size=18):
    """Measure with the same font file and pixel size used by pico2d."""
    return ceil(_measurement_font(size).getlength(normalize("NFC", str(string))))


def text(x, y, string, size=18, color=(255, 255, 255)):
    font(size).draw(x, y, normalize("NFC", str(string)), color)


def text_centered(x, y, string, size=18, color=(255, 255, 255)):
    """Centre visible glyphs rather than a font's padded line rectangle."""
    value = normalize('NFC', str(string))
    measured = _measurement_font(size)
    box = measured.getbbox(value)
    ink = measured.getmask(value).getbbox()
    if ink is None:
        return
    left, top, right, bottom = (box[0] + ink[0], box[1] + ink[1],
                                box[0] + ink[2], box[1] + ink[3])
    line_height = sum(measured.getmetrics())
    text(x - (left + right) / 2, y + (top + bottom - line_height) / 2,
         value, size, color)


def fit_text(string, max_width, size=18):
    """Keep short labels inside their box, including long JSON feedback."""
    value = normalize('NFC', str(string))
    if text_width(value, size) <= max_width:
        return value
    while value and text_width(value + '…', size) > max_width:
        value = value[:-1]
    return value + '…'
