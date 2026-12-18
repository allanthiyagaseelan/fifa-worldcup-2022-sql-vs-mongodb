-- Q3. Captains of the 2022 national teams.
-- Captains appear in the match rows as home_captain / away_captain, so the cleaning step
-- pivots them into one row per country (see clean.py::_captains).
SELECT first_name, last_name, country
FROM captains
ORDER BY country;
