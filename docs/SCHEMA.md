# Schema design

The same 64 matches, 680 players and 22 past tournaments are modelled twice. Nothing is dropped or
added between the two: both are built from the tidy tables produced by `fifa_wc2022/clean.py`, so a
difference in an answer is always a difference in modelling or in a query, never in the data.

## Relational (`sql/schema.sql`)

Eight tables, third normal form, one fact per place.

```
stadiums(venue PK, host_city)
population(country PK, population)
capitals(country PK, capital)
winners(year PK, winner_country, host)
managers(year PK, manager_name, winner_country)
captains(country PK, captain, first_name, last_name)
matches(match_id PK, match_date, kickoff, home_team, away_team,
        home_goals, away_goals, score, penalty_shootout,
        venue FK -> stadiums, attendance, home/away captain, home/away manager)
players(player + country PK, first_name, last_name, club, position,
        birth_year, matches_played, minutes, goals, assists,
        yellow_cards, red_cards)
```

`captains` is derived rather than given. The source has captains as `home_captain` / `away_captain`
on each match row, so every captain question would otherwise need the same `UNION` of home and away
rows. Pivoting once at load time into one row per country keeps Q3 and Q4 to a single scan, and
mirrors what the original coursework did with `INSERT IGNORE`.

## Document (`fifa_wc2022/documents.py`)

Two collections. Each one nests exactly what its questions need, so neither does a join.

### `countries` — 33 documents

```jsonc
{
  "Cname": "Argentina",
  "Capital": "Buenos Aires",
  "Population": 45510318,
  "Manager": "Lionel Scaloni",
  "players": [
    { "Name": "Lionel Messi", "Fname": "Lionel", "Lname": "Messi",
      "Height": null, "DOB": null, "Birth_year": 1987,
      "is_Captain": true, "Position": "Forward", "Club": "Paris S-G",
      "no_Yellow_cards": 1, "no_Red_cards": 0, "no_Goals": 7, "no_Assists": 3 }
  ],
  "win_history":      [ { "Year": 1978, "Host": "Argentina" }, … ],
  "winning_managers": [ { "Manager": "César Luis Menotti", "Year": 1978 }, … ]
}
```

33, not 32: the 32 teams that played in Qatar **plus Italy**, who have four titles but did not
qualify. Keeping only the participants would make Q1 return seven champions instead of eight.

### `stadiums` — 8 documents

```jsonc
{
  "Stadium": "Lusail Stadium",
  "city": "Lusail",
  "matches": [
    { "Match": { "Team1": "Argentina", "Team2": "France",
                 "Team1Score": 3, "Team2Score": 3, "Score": "3-3",
                 "Date": "2022-12-18", "Penalty_shootout": true,
                 "Teams": [ { "Country": "Argentina", "Goals": 3 },
                            { "Country": "France",    "Goals": 3 } ] } }
  ]
}
```

## Three deliberate departures from a literal reading of the brief

| Field | Why |
|---|---|
| `players[].Name` | Rebuilding the full name in a query with `$concat: [Fname, " ", Lname]` leaves a trailing space on single-name players — Richarlison, Fred, Rodrygo. Storing the joined form once removes a whole class of bug from Q8 and Q9. |
| `Match.Score` | Formatting `"3-3"` per query needs `$toString`, which not every MongoDB-compatible backend implements. |
| `Match.Teams` | The per-side view of the scoreline. SQL pivots this at query time with `UNION ALL` (`sql/q10.sql`); a document store is expected to store the shape its queries read. This is the clearest illustration in the project of where the two models put the same work. |

`Height` and `DOB` are in the schema because the brief asks for them, but the public dataset
publishes neither — only a birth year. They are stored as `null` rather than quietly dropped, so the
document shape still matches the specification and the gap is visible instead of hidden.

## Where each model is the easier one

| Question | Easier in | Why |
|---|---|---|
| 1, 2 (honours history) | about equal | Small lookup either way. |
| 3, 4, 8, 9 (players) | **documents** | The squad is already inside the country, so there is no join at all; SQL needs `players ⋈ captains ⋈ population`. |
| 5, 6, 7 (matches) | **documents** for 7 — `$size` on the nested array answers it outright — **SQL** for 5 and 6, where the row-per-match shape is the natural one and `$unwind` is pure overhead. |
| 10 (goals per country) | **SQL** | One `UNION ALL` pivots the scoreline into two rows. The document model has to carry `Teams` for the same effect, decided at write time, which only pays off if the query is known in advance. |

The pattern across the ten: the document model wins wherever a question stays inside one entity and
loses wherever it needs data re-pivoted across entities. Which is the same trade in both directions —
documents move work from query time to write time.
