-- Q10. Countries ranked by goals scored, taken from the match results.
-- Each match contributes two rows (one per side) before grouping.
SELECT country, SUM(goals) AS total_goals
FROM (
    SELECT home_team AS country, home_goals AS goals FROM matches
    UNION ALL
    SELECT away_team AS country, away_goals AS goals FROM matches
) per_team
GROUP BY country
ORDER BY total_goals DESC, country;
