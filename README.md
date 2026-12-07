# Astral Age — One Minute of Star Magic

[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/SkyScrapperR/astral-age-video/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/SkyScrapperR/astral-age-video/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

Entry for the make.fun bounty [Astral Age Sprint: One Minute of Star Magic](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c).

A 60-second vertical pilot for an 80s New Age space-magic fantasy series,
made end to end by its own program — original character, original visuals,
original sound. Nothing borrowed: every frame is drawn procedurally and
every note of the synth-pad soundtrack is synthesised.

## The story in 8 shots

1. **The Ridge** — Astra, the hooded traveller, stands on a chrome ridge
   under a two-moon nebula sky, staff in hand. The opening that has to
   grab you.
2. **The Ring** — Astra walks toward a giant chrome portal ring.
3. **The Sigil** — Close up: glowing cyan eyes under the hood, a golden
   sigil ignites in Astra's palm.
4. **The Bloom** — The sigil expands; chrome octahedra orbit in beams
   of light.
5. **The Tunnel** — Astra flies a tunnel of star-streaks and expanding
   chrome rings.
6. **The Isles** — A light bridge between floating chrome islands under
   a ringed planet.
7. **The Mirror** — Astra meets a luminous double of starlight; their
   sigils align.
8. **The Crown** — Finale: Astra on the peak, the sigil blazing like a
   second moon. *ASTRAL AGE.*

One character, one cloak (deep violet, gold hem), one staff, one sigil —
the same Astra in the first shot and the last, so the traveller is
remembered at the end.

## Files

- `video.mp4` — the video: 1080×1920, H.264 + AAC, 60 s.
- `keyframes.jpg` — the judge sheet: 8 stills, made from `video.mp4`
  with the exact commands from the competition's RULES.txt.
- `build_video.py` — the program that made the video (Pillow + numpy +
  ffmpeg). Run it to rebuild `video.mp4` and `audio.wav` from scratch;
  deterministic (fixed seed).
- `main.py` — the make.fun entrypoint (stdlib only): copies
  `keyframes.jpg` to `$MAKEFUN_OUTPUT_DIR/entry.png` and prints the path.
