# Original background scores

- calm.ogg — quiet mystery: 68 BPM, 32 bars (about 113 seconds).
- urgent.ogg — rhythmic variation: 132 BPM, 32 bars (about 58 seconds).
- Mono Vorbis, 32 kHz, seamless cyclic note/delay rendering.

These are original procedural instrumental compositions made for this project.
They contain no third-party recordings, samples, soundfonts, vocals or borrowed melodies.
The synthesis source and the complete score are in tools/build_music.py.
Both recordings and that synthesis source are dedicated under CC0-1.0:
to the extent of any copyright or related rights held in those contributions,
they may be used, modified and redistributed without attribution.
This dedication applies to these two music assets and their synthesis source;
it does not change the licensing of other game assets or dependencies.

Rebuild (optional): python tools/build_music.py
Build-only requirements: numpy and ffmpeg with the Vorbis encoder.
Playing the game requires neither; the packaged OGG files use pico2d/SDL_mixer.
