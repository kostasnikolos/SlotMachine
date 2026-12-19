# Audio provenance

One row per recorded source that ships in a sound. Synthesised layers (`scripts/ai/assetgen/synth.py`) need no entry:
they are ours by authorship. Asked for by `docs/audio_sourcing_brief.md` (recommendation 5).

## `scripts/blender/audio_src/` — used by `scripts/blender/cage_drop_audio.py` (cage-drop clip)

Fetched 2026-12-19 from Freesound. Each sound's page was checked for the CC0 1.0 deed
(creativecommons.org/publicdomain/zero/1.0) on that date. Edits: mono, 48 kHz, trimmed, normalised; in the mix they
are slowed (0.26x-0.7x), filtered and layered under the synthetic set.

| File | Source | Uploader | Licence | Cut |
| --- | --- | --- | --- | --- |
| `chain_heavy.wav` | [Big Metal Chain](https://freesound.org/s/199282/) | qubodup | CC0 1.0 | 6 s from 18.8 s |
| `chain_anchor.wav` | [anchor and chain.wav](https://freesound.org/s/347837/) | fennelliott | CC0 1.0 | 5 s from 18.0 s |
| `metal_creak.wav` | [Long Metal creaking](https://freesound.org/s/878048/) | AyaDrevis | CC0 1.0 | 8 s from 0.5 s |
| `metal_impact.wav` | [Metal Impact](https://freesound.org/s/879267/) | Qvantor | CC0 1.0 | first 4.2 s |
| `metal_stomp.wav` | [Big robot footstep 002](https://freesound.org/s/813053/) | AudioPapkin | CC0 1.0 | whole clip |
| `metal_hit_0.wav, metal_hit_1.wav` | [SFX Metal Shed Door - Hits, Clangs, Rattle](https://freesound.org/s/264889/) | EpicWizard | CC0 1.0 | 1.8 s from 72.4 s and from 163.6 s |
| `growl.wav` | [Monster Moan Groan Growl.mp3](https://freesound.org/s/643766/) | SnowFightStudios | CC0 1.0 | first 4.6 s |
| `whalesong.wav` | [LowWhalesong.wav](https://freesound.org/s/171945/) | RebekahDay | CC0 1.0 | 9 s from 4 s |

**Caveats**
- These were taken from Freesound's **HQ MP3 previews** (no account was used), not the uploaders' original files.
  Before a release build, sign in and download the originals, then re-run the cut so the masters are lossless.
- CC0 is the uploader's own declaration. Freesound does not verify that an uploader owned what they uploaded; the two
  creature clips ("Monster Moan Groan Growl", "LowWhalesong") are the ones to double-check or replace with a Sonniss
  recording before real-money release.
- Nobody has listened to the mix yet: levels were set from RMS readings per beat, not by ear.
