#!/usr/bin/env python3
"""Build index.html for the voiced live-Sprite demo from narration.json.

Narration timings are relative to the trimmed recording (source starts at 3.2 s
to remove the blank white page-load prefix).
"""
from __future__ import annotations

import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
DURATION = 120.16
TRIM_START = 3.2
VOICE_GAP = 0.18
MUSIC_VOLUME = 0.13

lines = json.loads((ROOT / "narration.json").read_text())
lines.sort(key=lambda line: float(line["start"]))
scheduled = []
prev_end = -999.0
for line in lines:
    start = float(line["start"])
    if start < prev_end + VOICE_GAP:
        start = round(prev_end + VOICE_GAP, 2)
    duration = float(line["duration"])
    end = round(start + duration, 3)
    if end > DURATION - 0.15:
        raise SystemExit(f"{line['id']} ends at {end:.2f}s, past film end {DURATION}")
    scheduled.append({**line, "start": round(start, 2), "duration": round(duration, 3), "end": end})
    prev_end = end

audio_lines = []
for line in scheduled:
    audio_lines.append(
        f'      <audio id="vo-{line["id"]}" class="clip" src="assets/voice/{line["id"]}.wav" '
        f'data-start="{line["start"]}" data-duration="{line["duration"]}" '
        f'data-track-index="10" data-volume="1" data-fade-in="0.02" data-fade-out="0.06"></audio>'
    )
audio_lines.append(
    f'      <audio id="bgm" class="clip" src="assets/bgm/track.wav" data-start="0" '
    f'data-duration="{DURATION}" data-track-index="11" data-volume="{MUSIC_VOLUME}" '
    f'data-fade-in="1.2" data-fade-out="2.5"></audio>'
)

html = f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1440, height=900" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      * {{
        margin: 0;
        padding: 0;
        box-sizing: border-box;
      }}
      html,
      body {{
        margin: 0;
        width: 1440px;
        height: 900px;
        overflow: hidden;
        background: #0f0f0e;
      }}
      body {{
        font-family: "Inter", sans-serif;
      }}
    </style>
  </head>
  <body>
    <div
      id="root"
      data-composition-id="main"
      data-start="0"
      data-duration="{DURATION}"
      data-width="1440"
      data-height="900"
      data-fps="25"
    >
      <video
        id="a-roll"
        class="clip"
        src="orbit-sprite-demo.mp4"
        playsinline
        data-start="0"
        data-duration="{DURATION}"
        data-media-start="{TRIM_START}"
        data-track-index="0"
        style="position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover"
        muted
      ></video>

      <!-- On-device Kokoro narration, timed to the recorded scenes -->
{chr(10).join(audio_lines[:len(scheduled)])}

      <!-- Generated instrumental bed under the narration -->
{chr(10).join(audio_lines[len(scheduled):])}
    </div>

    <script>
      const tl = gsap.timeline({{ paused: true }});
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
"""
(ROOT / "index.html").write_text(html)
(ROOT / "narration.json").write_text(json.dumps(scheduled, indent=2) + "\n")
for line in scheduled:
    print(f"{line['id']}: {line['start']:6.2f}–{line['end']:6.2f} ({line['duration']:.2f}s)")
print("wrote index.html")
