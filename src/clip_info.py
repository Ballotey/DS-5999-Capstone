"""Step 2: list every video with its real duration, frame rate and resolution.

This produces the data inventory table for the report (outputs/clip_inventory.csv), so the
durations in the report come straight from the files instead of being typed by hand.

Run:  python src/clip_info.py
"""
import cv2
import pandas as pd
from common import list_videos, OUTPUTS, to_mmss

# Gemini reports about 258 tokens per second of video (1 frame/sec) plus ~32 per second of audio.
TOKENS_PER_SECOND = 258 + 32

rows = []
for path in list_videos():
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 0
    frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    seconds = frames / fps if fps else 0
    rows.append({
        "clip": path.stem,
        "file": path.name,
        "session_type": "small-sided game" if path.stem.upper().startswith("SSG") else "crossing & finishing / other",
        "duration": to_mmss(seconds),
        "seconds": round(seconds, 1),
        "fps": round(fps, 1),
        "resolution": f"{width}x{height}",
        "size_mb": round(path.stat().st_size / 1e6, 1),
        "est_gemini_tokens": int(seconds * TOKENS_PER_SECOND),
    })

table = pd.DataFrame(rows)
OUTPUTS.mkdir(exist_ok=True)
table.to_csv(OUTPUTS / "clip_inventory.csv", index=False)
print(table.to_string(index=False))
print(f"\nTotal footage: {to_mmss(table.seconds.sum())} across {len(table)} clips. Saved to outputs/clip_inventory.csv")
print("Check the session_type column and fix it in the CSV if a file name doesn't say what kind of session it is.")
