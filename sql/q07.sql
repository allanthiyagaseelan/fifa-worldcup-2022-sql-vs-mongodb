-- Q7. Matches hosted per stadium.
-- LEFT JOIN from stadiums so a venue that hosted nothing would still appear, with a count of 0.
SELECT s.venue AS stadium,
       COUNT(m.match_id) AS matches_hosted
FROM stadiums s
LEFT JOIN matches m ON m.venue = s.venue
GROUP BY s.venue
ORDER BY matches_hosted DESC, stadium;
