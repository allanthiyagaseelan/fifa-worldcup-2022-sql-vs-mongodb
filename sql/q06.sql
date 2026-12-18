-- Q6. Matches where either side scored 4 or more, with stadium and host city.
-- The join only works because venue names were normalised in cleaning: the match file writes
-- "Lusail Iconic Stadium" where the stadium file writes "Lusail Stadium".
SELECT m.home_team AS team1,
       m.away_team AS team2,
       m.score,
       m.venue AS stadium,
       s.host_city
FROM matches m
JOIN stadiums s ON s.venue = m.venue
WHERE m.home_goals >= 4 OR m.away_goals >= 4
ORDER BY stadium, team1;
