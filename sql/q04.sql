-- Q4. Captains with the population of the country they captain.
SELECT c.captain, c.country, p.population
FROM captains c
JOIN population p ON p.country = c.country
ORDER BY p.population DESC, c.country;
