"""Step 3: send a practice video to Gemini and save the tagged KPI events as a CSV.

Two input modes, so the comparison is fair:
  --mode video   upload the whole video file (Gemini samples it at 1 frame/sec and also hears the audio)
  --mode frames  send still frames taken once per second, each labeled with its timestamp
                 (the same kind of input Claude got, because Claude can only read images)

Each clip can be run several times (--runs) to measure how consistent the model is.

Examples:
  python src/tag_video.py --clip SSG --mode video --runs 1 --resolution high
  python src/tag_video.py --clip SSG --mode video --runs 3
  python src/tag_video.py --clip SSG --mode frames --runs 3
  python src/tag_video.py --all --mode video --runs 1
"""
import argparse
import enum
import json
import time

import cv2
import pandas as pd
from google import genai
from google.genai import types
from pydantic import BaseModel

from common import (KPIS, OUTPUTS, PROMPT_FILE, find_video, list_videos,
                    load_settings, to_mmss, to_seconds)


# ---- The exact shape of answer we ask Gemini for (structured JSON output) ----
KPIEnum = enum.Enum("KPIEnum", {k: k for k in KPIS}, type=str)


class Confidence(str, enum.Enum):
    high = "high"
    medium = "medium"
    low = "low"


class Event(BaseModel):
    timestamp: str          # MM:SS
    team: str               # bib/shirt color
    kpi: KPIEnum
    completed: bool
    confidence: Confidence
    note: str


class TaggingResult(BaseModel):
    session_type: str       # what kind of drill the model thinks this is
    teams: list[str]        # the team colors it identified
    events: list[Event]


# ---- Building the input ----
def upload_video(client, path):
    """Upload a video with the Files API and wait until Google has finished processing it."""
    print(f"  uploading {path.name} ...")
    file = client.files.upload(file=str(path))
    while file.state.name == "PROCESSING":
        time.sleep(5)
        file = client.files.get(name=file.name)
    if file.state.name != "ACTIVE":
        raise RuntimeError(f"Upload failed for {path.name}: {file.state}")
    return file


def frames_as_parts(path, every_seconds=1.0, width=640, jpeg_quality=80):
    """Take one frame per second, shrink it, and label it with its timestamp."""
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    parts, t = [], 0.0
    while t * fps < total:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(t * fps))
        ok, frame = cap.read()
        if not ok:
            break
        h, w = frame.shape[:2]
        frame = cv2.resize(frame, (width, int(h * width / w)))
        ok, jpg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, jpeg_quality])
        parts.append(types.Part.from_text(text=f"Frame at {to_mmss(t)}"))
        parts.append(types.Part.from_bytes(data=jpg.tobytes(), mime_type="image/jpeg"))
        t += every_seconds
    cap.release()
    size_mb = sum(len(p.inline_data.data) for p in parts if p.inline_data) / 1e6
    print(f"  extracted {len(parts) // 2} frames ({size_mb:.1f} MB)")
    if size_mb > 18:
        print("  WARNING: over ~18 MB of frames may be rejected. Re-run with --frame-width 480.")
    return parts


FRAMES_NOTE = ("\n\nYou are not seeing the video itself. You are seeing still frames taken once per second, "
               "each preceded by a label with its timestamp. Use those labels for the timestamps.")


class DailyQuotaUsed(Exception):
    pass


def call_gemini(client, model, contents, resolution="default", max_tries=6):
    """Call the API, waiting and retrying when Google is busy (503) or we hit a per-minute limit (429).
    If the free tier's DAILY limit is used up, stop right away: waiting won't help until tomorrow."""
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=TaggingResult,
    )
    if resolution != "default":  # how much detail Gemini keeps from each frame (more detail = more tokens)
        config.media_resolution = getattr(types.MediaResolution, f"MEDIA_RESOLUTION_{resolution.upper()}")
    for attempt in range(1, max_tries + 1):
        try:
            return client.models.generate_content(model=model, contents=contents, config=config)
        except Exception as e:
            msg = str(e)
            if "429" in msg and "PerDay" in msg:
                raise DailyQuotaUsed(msg[:400])
            if attempt == max_tries:
                raise
            wait = 60 * attempt
            print(f"  call failed: {msg[:300]}")
            print(f"  waiting {wait}s and retrying ({attempt}/{max_tries - 1})...")
            time.sleep(wait)


def run_clip(client, model, clip, mode, runs, frame_width, resolution="default"):
    path = find_video(clip)
    label = mode if resolution == "default" else f"{mode}_{resolution}"  # e.g. video_high
    out_dir = OUTPUTS / "tags" / label
    if all((out_dir / f"{clip}_run{r}.csv").exists() for r in range(1, runs + 1)):
        print(f"  {clip} | {label}: all {runs} run(s) already done, skipping")
        return
    prompt = PROMPT_FILE.read_text()
    if mode == "video":
        media = [upload_video(client, path)]
    else:
        media = frames_as_parts(path, width=frame_width)
        prompt += FRAMES_NOTE

    out_dir.mkdir(parents=True, exist_ok=True)
    for run in range(1, runs + 1):
        if (out_dir / f"{clip}_run{run}.csv").exists():
            print(f"  {clip} | {label} | run {run}: already done, skipping")
            continue
        print(f"  {clip} | {label} | run {run}/{runs}")
        start = time.time()
        response = call_gemini(client, model, media + [prompt], resolution)
        seconds = time.time() - start

        result = TaggingResult.model_validate_json(response.text)
        usage = response.usage_metadata
        stem = f"{clip}_run{run}"
        (out_dir / f"{stem}.json").write_text(json.dumps({
            "clip": clip, "mode": label, "run": run, "model": model, "resolution": resolution,
            "seconds": round(seconds, 1),
            "prompt_tokens": usage.prompt_token_count,
            "output_tokens": usage.candidates_token_count,
            "session_type": result.session_type, "teams": result.teams,
        }, indent=2))

        rows = [{
            "clip": clip, "mode": label, "run": run,
            "timestamp": e.timestamp, "seconds": to_seconds(e.timestamp),
            "team": e.team, "kpi": e.kpi.value, "completed": e.completed,
            "confidence": e.confidence.value, "note": e.note,
        } for e in result.events]
        pd.DataFrame(rows).sort_values("seconds").to_csv(out_dir / f"{stem}.csv", index=False)
        print(f"    {len(rows)} events, {usage.prompt_token_count:,} input tokens, {seconds:.0f}s -> {out_dir.name}/{stem}.csv")
        if run < runs:
            time.sleep(20)  # stay under the free tier's tokens-per-minute limit


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--clip", help="video file name without extension, e.g. SSG")
    ap.add_argument("--all", action="store_true", help="run every video in the videos folder")
    ap.add_argument("--mode", choices=["video", "frames"], default="video")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--frame-width", type=int, default=640)
    ap.add_argument("--resolution", choices=["default", "low", "medium", "high"], default="default",
                    help="detail Gemini keeps per frame; results go to e.g. outputs/tags/video_high")
    args = ap.parse_args()

    key, model = load_settings()
    client = genai.Client(api_key=key)
    clips = [p.stem for p in list_videos()] if args.all else [args.clip]
    if clips == [None]:
        raise SystemExit("Give --clip NAME or --all")
    failed = []
    for c in clips:
        try:
            run_clip(client, model, c, args.mode, args.runs, args.frame_width, args.resolution)
        except DailyQuotaUsed as e:
            print(f"\nSTOPPED: the free tier's daily limit for {model} is used up.\n{e}\n"
                  "Run the same command again tomorrow; finished runs are kept and skipped.")
            raise SystemExit(1)
        except Exception as e:
            print(f"  FAILED on {c}: {str(e)[:300]}\n  Moving on to the next clip.")
            failed.append(c)
    if failed:
        print(f"\nThese clips did not finish: {failed}. Run the same command again later; "
              "finished runs are skipped automatically.")
    else:
        print("\nAll done.")
