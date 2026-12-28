# Orbit — live-Sprite demo with voiceover and music

**Watch:** [`orbit-sprite-demo-voice.mp4`](orbit-sprite-demo-voice.mp4) — 1440×900, 25 fps, 2:00.17, 7.8 MB, H.264 + AAC stereo 48 kHz, −16.3 LUFS / −1.5 dBTP.

This HyperFrames project edits the live-Sprite screen recording
(`orbit-sprite-demo.mp4`, originally 123.36 s) into a narrated demo:

- **Trim:** the first 3.2 s of blank white page-load frames are removed; all
  narration timings are relative to the trimmed 120.16 s film.
- **Narration:** 18 on-device **Kokoro-82M** lines (`af_heart`, speed 1.0),
  generated locally in `assets/voice/` and placed on individual timed audio
  clips. Text and timings are in `narration.json`; `scripts/build_index.py`
  adjusts small overlaps and regenerates `index.html`.
- **Music:** an original locally synthesized electronic tech score (from the
  same workspace's prior HyperFrames score stem, ingested via `media-use` to
  `.media/audio/bgm/bgm_001.wav`), crossfade-looped to 120.16 s as
  `assets/bgm/track.wav` and mixed at gain 0.13 (−17.7 dB) beneath the
  narration with 1.2 s fade-in / 2.5 s fade-out.
- **Source video:** the original recording is kept muted on `#a-roll` with
  `data-media-start="3.2"`; its burned-in captions serve as the visual
  subtitles for the voiceover.
- **Audio master:** after the HyperFrames render, the audio stream was raised
  +3.2 dB and limited to −1.5 dBTP (video stream copied untouched) to bring
  the mix from −19.5 LUFS to −16.3 LUFS for normal playback loudness.

No HeyGen sign-in or cloud credits were used. Narration is synthetic; the
music bed is original locally synthesized audio, not a library or catalog
track.

## Rebuild

```bash
# from this folder
node /root/.config/opencode/skills/hyperframes/scripts/plugin-cli.mjs check
node /root/.config/opencode/skills/hyperframes/scripts/plugin-cli.mjs render \
  -o orbit-sprite-demo-voice.mp4 --fps 25 --quality looks --workers 4 \
  --video-frame-format png

# optional audio loudness master (video stream copied)
ffmpeg -i orbit-sprite-demo-voice.mp4 -map 0:v:0 -map 0:a:0 -c:v copy \
  -af "volume=3.2dB,alimiter=limit=0.84:attack=5:release=60:level=false" \
  -c:a aac -b:a 192k -ar 48000 -movflags +faststart /tmp/orbit-master.mp4
```

The voice WAVs can be regenerated with the HyperFrames `tts` CLI (Kokoro
model cached under `~/.cache/hyperframes/tts`) using the text and IDs in
`narration.json`, or with the local `kokoro_onnx` Python package.

## Audio credits

- Voice: **Kokoro-82M** (`af_heart`), generated on-device.
- Music: original locally synthesized score (reused from
  `open-source-advantage/audio/music.wav`), crossfade-looped to the film length.
- SFX: none.
