"""Original deterministic scores; no sampled instruments or borrowed recordings.

Rebuild: python tools/build_music.py (build-only requirements: numpy, ffmpeg).
Runtime only uses the shipped OGG files and pico2d.
"""
from pathlib import Path
import subprocess
import tempfile
import wave
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RATE = 32000


def render(name, bpm):
    beat = 60 / bpm
    duration = 32 * 4 * beat
    count = round(RATE * duration)
    mix = np.zeros(count, dtype=np.float64)
    rng = np.random.default_rng(148)

    def tone(midi, start, beats, gain, voice):
        n = round(beats * beat * RATE)
        t = np.arange(n) / RATE
        f = 440 * 2 ** ((midi - 69) / 12)
        attack = np.minimum(1, t / (.045 if voice == 'pad' else .012))
        release = np.minimum(1, (n / RATE - t) / (.38 if voice == 'pad' else .07))
        if voice == 'bell':
            sound = np.sin(2*np.pi*f*t) + .27*np.sin(2*np.pi*f*2.001*t)*np.exp(-2*t)
            env = np.exp(-2.4*t) * attack * release
        elif voice == 'pad':
            sound = (.55*np.sin(2*np.pi*f*t) + .25*np.sin(2*np.pi*f*1.002*t)
                     + .12*np.sin(2*np.pi*f*2*t))
            env = attack * release * (.88 + .12*np.cos(2*np.pi*.35*t))
        elif voice == 'pulse':
            sound = np.sin(2*np.pi*f*t)+.32*np.sin(2*np.pi*2*f*t)+.12*np.sin(2*np.pi*3*f*t)
            env = attack * release * np.exp(-8*t)
        else:
            sound = np.sin(2*np.pi*f*t)
            env = attack * release * np.exp(-1.1*t)
        signal = gain * sound * env
        # Delay wraps around the exact bar length for a clean repeating tail.
        for delay, amount in ((0, 1), (.23, .16), (.46, .07)):
            indices = (round((start * beat + delay) * RATE) + np.arange(n)) % count
            np.add.at(mix, indices, signal * amount)

    # E minor / C major / A minor / B suspended. Eight-bar original motif.
    chords = [(40, 52, 55, 59), (36, 48, 52, 55), (33, 45, 48, 52), (35, 47, 54, 57)]
    motif = [(71, 0, 1.4), (67, 2, 1.5), (66, 5, 1), (64, 7, 2),
             (67, 10, 1), (71, 12, 2), (69, 15, 1), (64, 18, 2),
             (62, 21, 1.5), (66, 24, 1.4), (69, 27, 1), (66, 30, 1.5)]
    for bar in range(32):
        chord = chords[(bar // 2) % 4]
        for note in chord[1:]:
            tone(note, bar*4, 4.2, .025 if name == 'calm' else .018, 'pad')
        tone(chord[0], bar*4, 3.8, .09, 'bass')
        if name == 'calm':
            for i, degree in enumerate((1, 2, 3, 2)):
                tone(chord[degree]+12, bar*4+i, .9, .065, 'bell')
        else:
            for i, degree in enumerate((1, 2, 3, 2, 1, 3, 2, 3)):
                tone(chord[degree], bar*4+i*.5, .42, .11, 'pulse')
            for i in range(4):
                tone(chord[0]-12, bar*4+i, .28, .15, 'pulse')
                n = round(.05 * RATE)
                tick = rng.normal(0, 1, n) * np.exp(-np.arange(n)/(RATE*.009)) * .021
                ix = (round((bar*4+i+.5)*beat*RATE)+np.arange(n)) % count
                np.add.at(mix, ix, tick)
    for block in range(4):
        for note, at, length in motif:
            tone(note, block*32+at, length, .085 if name == 'calm' else .055, 'bell')
    mix *= (.62 if name == 'calm' else .74) / max(.001, np.max(np.abs(mix)))
    pcm = np.round(np.clip(mix, -1, 1)*32767).astype('<i2')
    target = ROOT / 'assets' / 'audio' / (name + '.ogg')
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        wav = Path(temp) / 'score.wav'
        with wave.open(str(wav), 'wb') as out:
            out.setnchannels(1); out.setsampwidth(2); out.setframerate(RATE); out.writeframes(pcm.tobytes())
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(wav), '-c:a', 'libvorbis', '-q:a', '3', str(target)], check=True)
    print(name, 'seconds', round(duration, 2), 'peak', round(float(np.max(np.abs(mix))), 3), 'bytes', target.stat().st_size)


if __name__ == '__main__':
    render('calm', 68)
    render('urgent', 132)
