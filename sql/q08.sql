-- Q8. Players sent off at least once.
SELECT player, country, red_cards
FROM players
WHERE red_cards > 0
ORDER BY country, player;
