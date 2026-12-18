-- Q5. Matches that ended in a draw.
-- home_goals / away_goals are the 90/120-minute goals; a penalty shoot-out does not change
-- the match result, so knock-out ties decided on penalties are included here.
SELECT home_team AS team1,
       away_team AS team2,
       score
FROM matches
WHERE home_goals = away_goals
ORDER BY team1, team2;
