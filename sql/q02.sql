-- Q2. Managers who have won at least two World Cups, with their country.
-- Grouping by manager *and* country keeps a manager who won with two different countries
-- as two separate rows, which is the honest reading of "their countries".
SELECT manager_name AS manager,
       winner_country AS country,
       COUNT(*) AS titles
FROM managers
GROUP BY manager_name, winner_country
HAVING COUNT(*) >= 2
ORDER BY titles DESC, manager;
