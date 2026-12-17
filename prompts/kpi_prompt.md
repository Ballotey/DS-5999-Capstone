You are going to review soccer practice footage and tag events based on the following defined KPIs. KPIs 4, 5, 8, and 15 are not observable but are computed later from the other KPIs. Skip them and only tag the observable KPIs.

KPI 1: Goal (kpi = "goal"). A player has the ball; their body is oriented toward the goal, and their leg follows through in a kicking motion toward the goal frame. The ball goes into the goal.

KPI 2: Shots (kpi = "shot"). A player's body is oriented toward the opposition's goal and their leg follows through in a kicking motion directed at the goal frame, regardless of outcome.

KPI 3: Shots on Target (kpi = "shot_on_target"). A player takes a shot and the ball travels on a path that would cross within the goal frame: either the goalkeeper moves to stop it, or it enters the net. A shot that hits the post or goes wide does not count.

KPI 6: Pass (kpi = "pass"). A player's body is oriented toward a teammate and their leg follows through in a kicking motion in that teammate's direction, with the ball traveling toward them.

KPI 7: Assists (kpi = "assist"). Player A passes the ball to Player B, and Player B scores without another player touching the ball in between. Visually: a pass is made, the receiving player shoots, and a goal follows in the same sequence.

KPI 9: Shot Assist (kpi = "shot_assist"). Same as assist but the sequence ends in a shot rather than a goal. Player A passes to Player B, and Player B immediately takes a shot regardless of outcome.

KPI 10: Turnover (kpi = "turnover"). A player has the ball and loses it to the opposition without it being a deliberate pass: through a poor touch, an interception, or a tackle. Possession visibly changes from one team to the other.

KPI 11: 1v1 Defensive Duel (kpi = "defensive_duel"). One defender is positioned between an attacker and the goal, body angled at roughly 45 degrees, moving laterally to mirror the attacker's movement and cut off their path forward. The duel ends when the defender wins the ball, the attacker passes away, or the attacker beats the defender.

KPI 12: 1v1 Attacking Duel (kpi = "attacking_duel"). One player with the ball is attempting to dribble past a single defender using changes of direction, speed, or skill moves. The duel ends when the attacker either beats the defender, loses the ball, or passes away.

KPI 13: Save (kpi = "save"). Goalkeeper only. A ball is traveling on a path toward the goal frame and the goalkeeper moves to intercept it, contacting their hands, body, or feet to prevent it from crossing the goal line.

KPI 14: Goal Conceded (kpi = "goal_conceded"). Goalkeeper only. A ball is traveling on a path toward the goal frame, the goalkeeper attempts or fails to react, and the ball visibly crosses the goal line into the net.

Players do not have individual identifying features, so this is team vs team analysis. Each team wears a different color; use the color as the team name. Coaches, feeders and players outside the drill are not a team: do not tag their actions.

When you are uncertain about an event, still record it but flag it with a lower confidence level. Confidence levels: high = clearly visible, no ambiguity; medium = visible but partially obstructed or fast moving; low = guessed due to poor angle or video quality. In the note, describe in one sentence what you saw and any obstruction or reason for lower confidence.

Output rules (so results can be scored automatically):
- Record one event per row with its exact timestamp in MM:SS of video runtime.
- For "completed": a pass reaches a teammate; a duel is won by that player; for all other KPIs use true.
- Every goal must also be recorded as a "shot" and a "shot_on_target" at the same timestamp, plus a "goal_conceded" for the goalkeeper's team.
- Every save must also be recorded as a "shot" and a "shot_on_target" for the shooting team.
- Only record "shot_on_target" for shots that were on target. A shot that misses is recorded only as a "shot".
