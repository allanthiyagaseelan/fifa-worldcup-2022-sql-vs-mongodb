# FIFA World Cup 2022 — the same ten questions in SQL and MongoDB

[![CI](https://github.com/allanthiyagaseelan/fifa-worldcup-2022-sql-vs-mongodb/actions/workflows/ci.yml/badge.svg)](https://github.com/allanthiyagaseelan/fifa-worldcup-2022-sql-vs-mongodb/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%20%7C%203.12-blue)
![License](https://img.shields.io/badge/license-MIT-green)

Ten questions about the 2022 World Cup, answered twice: once from a normalised relational schema
and once from nested MongoDB documents, both built from the same cleaned data. Every answer is then
**checked against the other engine**, row for row.

That cross-check is the point. Two queries written against two different data models are an
independent implementation of the same question, so when they agree each is evidence for the other,
and when they disagree the disagreement is worth reading. One of them was — see
[What the cross-check caught](#what-the-cross-check-caught).

```
$ fifa run
relational backend: sqlite   document backend: mongomock

 1. Retrieve the list of countries that have won at least one World Cup.          8 rows  [ok ]
 2. Managers who have won at least two World Cups.                                1 rows  [ok ]
 3. Captains of their national teams.                                            32 rows  [ok ]
 4. Captains with their country's population.                                    32 rows  [ok ]
 5. Matches that ended in a draw.                                                15 rows  [ok ]
 6. Matches where a team scored 4 or more goals, with stadium and host city.      7 rows  [ok ]
 7. Matches hosted per stadium.                                                   8 rows  [ok ]
 8. Players who received at least one red card.                                   4 rows  [ok ]
 9. Top scorers.                                                                  1 rows  [ok ]
10. Countries ranked by goals scored.                                            32 rows  [ok ]

Engines agree on 10/10 questions.
```

## Quick start

No database server needed. SQLite is built into Python and the MongoDB side runs on `mongomock`,
so a clone goes from nothing to all ten answers in a few seconds.

```bash
git clone https://github.com/allanthiyagaseelan/fifa-worldcup-2022-sql-vs-mongodb.git
cd fifa-worldcup-2022-sql-vs-mongodb
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

fifa run                 # all ten questions, both engines, written to outputs/
fifa query 6             # one question: the SQL, the pipeline and the rows, side by side
pytest                   # 48 tests
```

The data is in the repository (`data/raw/`, ~120 KB, public sources), so there is nothing to
download.

## Results

Full output, including every query and all rows, is regenerated into
[`outputs/RESULTS.md`](outputs/RESULTS.md). The short version:

| # | Question | Rows | Answer |
|---|---|---:|---|
| 1 | Countries that have won at least one World Cup | 8 | Argentina, Brazil, England, France, Germany, Italy, Spain, Uruguay |
| 2 | Managers with two or more titles | 1 | Vittorio Pozzo (Italy, 1934 and 1938) |
| 3 | Captains of the 32 national teams | 32 | Messi, Ryan, Hazard, … |
| 4 | Captains with their country's population | 32 | ranked by population |
| 5 | Matches that ended in a draw | 15 | includes ties decided on penalties |
| 6 | Matches with a side scoring 4+ | 7 | with stadium and host city |
| 7 | Matches hosted per stadium | 8 | Lusail 10, Al Bayt 9, … (64 in total) |
| 8 | Players sent off | 4 | Dumfries, Aboubakar, Cheddira, Hennessey |
| 9 | Top scorer | 1 | Kylian Mbappé, France, 8 goals |
| 10 | Countries by goals scored | 32 | France 16, Argentina 15, … (172 in total) |

## What the cross-check caught

**1. A join that silently loses a match.** Question 6 returned 6 rows from the first relational
build and 7 from MongoDB. Neither query was wrong. The match file calls one venue *Lusail Iconic
Stadium* while the stadium file calls it *Lusail Stadium*, so an inner join on the raw name drops
every match played at the biggest venue in the tournament — including a 4-goal game. An inner join
fails silently: there is no error, just a smaller answer. `tests/test_queries.py` pins this as a
regression test, asserting that the raw names still give 6 and the normalised names give 7.

**2. Two goals that belong to a team but to no player.** Summing each country's goals from the
match scorelines gives 172. Summing their players' individual goal tallies gives 170, with Australia
and Canada each one short. The gap is the tournament's two own goals: an own goal counts for the team
on the scoreboard but is credited to the opposing player in the statistics. Question 10 says "based
on match results", so the scoreline total is the right one — but the two numbers are easy to use
interchangeably, and they are not the same number.

Both are in the test suite, so neither can quietly regress.

## How it works

```
data/raw/*.csv                     public source data, unmodified
      │
      ▼  clean.py        parse scores, reconcile country and venue names, split player names
tidy tables  ────────────┬──────────────────────────────┐
      │                  │                              │
      ▼ relational.py    │                              ▼ documents.py
 8 normalised tables     │                     countries + stadiums documents
      │                  │                              │
      ▼ sql/q01..q10.sql │                              ▼ mongo/q01..q10.json
   SQL answers ──────────┴──► compare.py ◄──────────── MongoDB answers
                               row-for-row check
                                      │
                                      ▼
                        outputs/RESULTS.md · outputs/queries/*.json
```

The cleaning step is where the real work is. The raw files need the score parsed out of strings like
`(4) 1–1 (2)` — a penalty shoot-out, which is still a draw in the match result — country names
reconciled across files (`IR Iran` / `Iran`, `Korea Republic` / `South Korea`), venue names
reconciled, BOMs stripped, and player names split into first and last. All of it is in
[`clean.py`](src/fifa_wc2022/clean.py) with the reason for each rule, and `fifa clean` prints a
data-quality report of anything still unmatched.

The two schemas and where each one wins are set out in **[docs/SCHEMA.md](docs/SCHEMA.md)**. The
short version: nesting the squad inside the country makes the player questions join-free, and makes
question 10 awkward enough to need a field shaped for it at write time — which is the trade in one
sentence.

## Running against real servers

The SQL avoids vendor-specific functions and the pipelines are plain JSON handed to the driver
untouched, so the same files run on a real server:

```bash
fifa run --mysql-uri "mysql+pymysql://user:password@localhost/fifa_2022"
fifa run --mongo-uri "mongodb://localhost:27017"
```

(`pip install -e ".[servers]"` for the MySQL driver.) `fifa documents` writes `countries.json` and
`stadiums.json` for `mongoimport` or the Atlas import wizard.

## Project structure

```
├── data/raw/                    source CSVs (match, player, stadium, population, capital, honours)
├── sql/
│   ├── schema.sql               8 tables, portable across SQLite and MySQL
│   └── q01.sql … q10.sql        one file per question, commented
├── mongo/q01.json … q10.json    one aggregation pipeline per question
├── src/fifa_wc2022/
│   ├── clean.py                 raw CSVs -> tidy tables, with the data-quality rules
│   ├── relational.py            schema + load + SQL execution
│   ├── documents.py             COUNTRY and STADIUM document builders
│   ├── documentstore.py         mongomock / MongoDB loading and aggregation
│   ├── queries.py               the ten questions and their resolved ambiguities
│   ├── compare.py               cross-engine check and report generation
│   └── cli.py                   the `fifa` command
├── tests/                       48 tests, including both findings above
├── docs/SCHEMA.md               relational vs document design
└── outputs/                     generated: RESULTS.md, per-question JSON, documents
```

## Data

| Source | Used for |
|---|---|
| [FIFA World Cup 2022 match data](https://www.kaggle.com/datasets/swaptr/fifa-world-cup-2022-match-data) (Kaggle) | 64 matches: teams, scores, venues, captains, managers |
| [FIFA World Cup 2022 player data](https://www.kaggle.com/datasets/swaptr/fifa-world-cup-2022-player-data) (Kaggle) | 680 players: goals, assists, cards, clubs |
| Wikipedia | World Cup winners and winning managers, 1930–2022 |
| Compiled by hand | stadiums and host cities, country populations and capitals |

## About this repository

The ten questions come from a university database assignment; everything here is a rewrite built
around them. Hand-edited intermediate CSVs are replaced by a reproducible cleaning step, the
relational and document halves are brought together so that each one checks the other, and the
result is a test suite and a single command rather than a folder of screenshots.

## Licence

MIT (code). The source data belongs to its original publishers and is included under their terms for
non-commercial, educational use.
