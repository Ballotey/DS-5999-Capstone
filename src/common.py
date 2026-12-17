"""Shared helpers used by every script in this project."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # the project folder
VIDEOS = ROOT / "videos"
OUTPUTS = ROOT / "outputs"
GROUND_TRUTH = ROOT / "data" / "ground_truth" / "ground_truth.csv"
PROMPT_FILE = ROOT / "prompts" / "kpi_prompt.md"

VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v", ".avi", ".mkv"}

# The observable KPIs the model is allowed to tag (see prompts/kpi_prompt.md).
KPIS = ["goal", "shot", "shot_on_target", "pass", "assist", "shot_assist",
        "turnover", "defensive_duel", "attacking_duel", "save", "goal_conceded"]

# The KPIs I hand-tagged in the ground truth, so these are the ones we can score.
SCORED_KPIS = ["shot", "shot_on_target", "goal", "save", "turnover"]

# How one hand-tagged ground-truth event expands into KPI rows.
# Example: a goal is also a shot and a shot on target.
GT_EXPANSION = {
    "goal":        ["shot", "shot_on_target", "goal"],
    "shot_saved":  ["shot", "shot_on_target", "save"],
    "shot_missed": ["shot"],
    "turnover":    ["turnover"],
}


def to_seconds(mmss) -> float:
    """'01:23' -> 83.0. Also accepts '1:02:03' and plain numbers."""
    if isinstance(mmss, (int, float)):
        return float(mmss)
    parts = [float(p) for p in str(mmss).strip().split(":")]
    seconds = 0.0
    for p in parts:
        seconds = seconds * 60 + p
    return seconds


def to_mmss(seconds: float) -> str:
    seconds = int(round(seconds))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def list_videos():
    return sorted(p for p in VIDEOS.iterdir() if p.suffix.lower() in VIDEO_EXTENSIONS)


def find_video(clip: str) -> Path:
    """Find the video file for a clip name like 'SSG' (file name without extension)."""
    for p in list_videos():
        if p.stem == clip:
            return p
    raise FileNotFoundError(f"No video named '{clip}' in {VIDEOS}. Available: {[p.stem for p in list_videos()]}")


def load_settings():
    """Read the API key and model name from the .env file."""
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    key = os.getenv("GEMINI_API_KEY", "")
    if not key or key == "paste-your-key-here":
        raise SystemExit("No API key found. Copy .env.example to .env and paste your Gemini API key into it.")
    return key, os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
