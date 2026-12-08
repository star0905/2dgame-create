"""Rebuild the bundled Korean UI font (build-only dependency: fonttools)."""
import argparse
from pathlib import Path
from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]


def build(source, face=1):
    font = TTFont(source, fontNumber=face)
    points = set(range(0x20, 0x7f))
    points.update(range(0xac00, 0xd7a4))  # Every modern Hangul syllable, including future JSON dialogue.
    points.update(range(0x1100, 0x1200))
    points.update(range(0x3131, 0x318f))
    points.update((0xb7, 0xd7, 0x2026, 0x2190, 0x2191, 0x2192, 0x2193,
                   0x25cf, 0x3000, 0x2018, 0x2019, 0x201c, 0x201d))
    for pattern in ('*.py', 'data/*.json'):
        for path in ROOT.glob(pattern):
            points.update(map(ord, path.read_text(encoding='utf-8')))
    options = subset.Options()
    options.layout_features = []
    options.name_IDs = ['*']
    options.name_languages = ['*']
    options.drop_tables += ['DSIG']
    worker = subset.Subsetter(options=options)
    worker.populate(unicodes=points)
    worker.subset(font)
    names = {1:'CrimeGame UI', 3:'CrimeGameUI Regular', 4:'CrimeGame UI Regular',
             6:'CrimeGameUI-Regular', 16:'CrimeGame UI', 17:'Regular'}
    for record in font['name'].names:
        if record.nameID in names:
            record.string = names[record.nameID].encode(record.getEncoding(), errors='replace')
    cff = font['CFF '].cff
    cff.fontNames[0] = 'CrimeGameUI-Regular'
    cff.topDictIndex[0].FamilyName = 'CrimeGame UI'
    cff.topDictIndex[0].FullName = 'CrimeGame UI Regular'
    output = ROOT / 'assets/fonts/CrimeGameUI.otf'
    font.save(output)
    print(output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', help='Path to NotoSansCJK-Regular.ttc')
    parser.add_argument('--face', type=int, default=1, help='Korean face index in the TTC')
    args = parser.parse_args()
    build(args.source, args.face)
