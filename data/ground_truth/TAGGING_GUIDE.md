# How to hand-tag the ground truth

This is the "answer key" the AI is scored against. Do it **before** looking at the AI's tags for that clip, so they don't influence you.

Open `ground_truth.csv` in Excel (or Google Sheets, then download as CSV). Add one row per event:

| column | what to put |
|---|---|
| clip  | the video file name without `.mp4`, exactly, e.g. `SSG` |
| time  | when the ball is struck (or lost), `MM:SS`, e.g. `00:25` |
| team  | the color of the team doing it (the shooter's team for shots and goals) |
| event | one of the four words below |
| notes | optional, anything unclear |

The four events (you don't need soccer expertise for these):

- `goal`: the ball ends up in the net.
- `shot_saved`: a shot that the goalkeeper stops (it would have gone in otherwise).
- `shot_missed`: a shot that goes wide, over, hits the post, or is blocked by a field player before reaching the keeper.
- `turnover`: one team clearly loses the ball to the other (bad touch, interception, tackle). A deliberate pass to an opponent does not count. Use this in the small-sided game only.

You only write the event once. The code works out the rest: a `goal` also counts as a shot and a shot on target; a `shot_saved` counts as a shot, a shot on target and a save.

Tips:
- Pause and rewind as much as you need. Use the time the ball is **struck**.
- If you really can't tell what happened, still add the row and write `unsure` in notes.
- Passes a coach or feeder plays into the drill are not events.

Example rows:

```
clip,time,team,event,notes
SSG,00:25,Dark,goal,
SSG,00:44,Dark,shot_saved,
SSG,02:45,Dark,shot_missed,went just wide
SSG,00:15,Green,turnover,
```
