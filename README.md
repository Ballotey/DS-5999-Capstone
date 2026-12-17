# Automated KPI Tagging of Soccer Practice Video

Capstone project (DS-5999), Vanderbilt Soccer. Benardicta Allotey.

This project sends soccer practice video to Google's Gemini model, asks it to tag performance events (goals, shots, saves, turnovers, passes, duels and more) with timestamps and confidence ratings, and then **measures how accurate those tags are** against a hand-tagged answer key.

## What the code does

```
videos/*.mp4 ──► clip_info.py ──► outputs/clip_inventory.csv         (data inventory)
      │
      └──► tag_video.py ──► outputs/tags/<mode>/<clip>_run<n>.csv    (AI tags, structured)
              --mode video   whole video file (1 frame/sec + audio)
              --mode frames  1 still frame/sec, timestamp-labeled (same input Claude got)
                                     │
data/ground_truth/ground_truth.csv ──┴──► evaluate.py ──► outputs/eval/*.csv
                                                            │
                                                            └──► make_figures.py ──► outputs/figures/
```

| Script | Purpose |
|---|---|
| `src/check_setup.py` | Confirms the API key works and lists available Gemini models |
| `src/clip_info.py` | Duration, frame rate, resolution and token estimate for every video |
| `src/tag_video.py` | Calls the Gemini API with the KPI prompt and a strict JSON schema; repeats runs to measure consistency; skips finished runs and retries on rate limits |
| `src/evaluate.py` | Matches AI tags to the ground truth within ±3 s; precision, recall and F1 per KPI; accuracy by confidence level; run-to-run agreement; confusion table |
| `src/make_figures.py` | Timeline, accuracy, confidence and count charts; annotated frames of right and wrong tags; camera comparison |
| `prompts/kpi_prompt.md` | The KPI definitions written in visual terms, plus output rules |

**Why two input modes?** Claude only accepts images, so in my first tests Claude saw still frames while Gemini saw the full video. That mixes two things up: which model, and what input. Running Gemini on both the video and the same 1-frame-per-second stills separates them.

---

## How to run it (step by step)

### 1. Install Python and the packages (one time)
1. Install Python 3.10 or newer from https://www.python.org/downloads/ (on Windows, tick **"Add Python to PATH"** during install).
2. Open a terminal **in this project folder**:
   - Mac: right-click the folder in Finder → *New Terminal at Folder*.
   - Windows: open the folder in File Explorer, click the address bar, type `cmd`, press Enter.
3. Run these one at a time:
   ```
   python -m venv .venv
   ```
   Mac: `source .venv/bin/activate`   Windows: `.venv\Scripts\activate`
   ```
   pip install -r requirements.txt
   ```
   (On a Mac, if `python` isn't found, use `python3`.) Each time you open a new terminal later, run the `activate` line again.

### 2. Get a free Gemini API key
1. Go to https://aistudio.google.com and sign in with a Google account.
2. Click **Get API key** → **Create API key**. Copy it.
3. In this folder, make a copy of `.env.example` and name the copy `.env`. Open `.env` in a text editor and replace `paste-your-key-here` with your key. Save.
4. Never share the key or upload `.env` anywhere (it's already excluded from GitHub by `.gitignore`).

### 3. Add the videos and check everything works
Copy all practice videos into the `videos` folder, then:
```
python src/check_setup.py
python src/clip_info.py
```
If the model in `.env` isn't in the list `check_setup.py` prints, change `GEMINI_MODEL` to one that is (pick one with "flash" in the name).

### 4. Hand-tag the answer key (before looking at new AI output)
Follow `data/ground_truth/TAGGING_GUIDE.md` and fill in `data/ground_truth/ground_truth.csv` for **SSG** and one **crossing & finishing** clip.

### 5. Run the AI
```
python src/tag_video.py --clip SSG_4_comp --mode video --runs 3
python src/tag_video.py --clip SSG_4_comp --mode frames --runs 3
python src/tag_video.py --clip "C&F_comp" --mode video --runs 3
python src/tag_video.py --clip "C&F_comp" --mode frames --runs 3
python src/tag_video.py --all --mode video --runs 1
```
Use the file name without `.mp4`, in quotes if it has spaces. The free tier has per-minute and per-day limits; the script waits and retries automatically. If it says the daily quota is used up, run the rest the next day (it resets at midnight Pacific).

### 6. Score it and make the figures
```
python src/evaluate.py
python src/make_figures.py --annotate 4 --camera SSG_4_comp@00:40 "C&F_comp@01:10"
```
Pick `--camera` times where the field is clearly visible in each clip.

### 7. Results
- `outputs/eval/metrics_by_kpi.csv`: precision, recall, F1 per KPI and input mode
- `outputs/eval/metrics_by_confidence.csv`: accuracy of high vs medium vs low confidence tags
- `outputs/eval/consistency.csv`: how much repeated runs agree
- `outputs/eval/events_scored.csv`: every tag marked correct (TP), wrong (FP) or missed (FN)
- `outputs/eval/confusions.csv`: for each wrong tag, what really happened at that moment (e.g. a "save" that was a goal)
- `outputs/figures/`: charts and annotated frames for the report

`data/prior_runs/` holds my earlier Gemini web-app tagging sheets in the same format; any whose clip has ground truth is scored alongside the API runs.

**Optional resolution test.** By default the API watches video at reduced detail. To rerun at higher detail (results go to `outputs/tags/video_high` and are scored as a separate input):
```
python src/tag_video.py --clip "C&F_comp" --mode video --runs 1 --resolution high
```

## Limitations
- Ground truth was tagged by one non-expert, so only the simplest KPIs (shots, goals, saves, turnovers) are scored.
- Players have no numbers, so all tags are at the team (shirt color) level.
- Results come from a small number of clips and depend on the Gemini model version used.
