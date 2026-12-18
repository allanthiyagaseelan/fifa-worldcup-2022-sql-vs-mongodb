-- Q9. Top scorers: every player tied at the highest goal tally.
-- The sub-query avoids hard-coding a LIMIT, so a shared Golden Boot would return both players.
SELECT player, country, goals
FROM players
WHERE goals = (SELECT MAX(goals) FROM players)
ORDER BY player;
