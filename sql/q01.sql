-- Q1. Countries that have won at least one World Cup.
-- The winners table is one row per tournament, so DISTINCT collapses repeat champions.
SELECT DISTINCT winner_country AS country
FROM winners
ORDER BY country;
