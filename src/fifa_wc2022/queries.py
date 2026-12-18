"""The ten assignment questions, each with a SQL statement and a MongoDB pipeline.

Both engines are made to return **the same column names in the same units**, which is what lets
:mod:`fifa_wc2022.compare` check one against the other row for row. Where a question is ambiguous
enough that the two models would answer different things, the ambiguity is resolved here once and
recorded in ``note`` rather than being left to the individual query.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

SQL_DIR = Path(__file__).resolve().parents[2] / "sql"
MONGO_DIR = Path(__file__).resolve().parents[2] / "mongo"


@dataclass(frozen=True)
class Question:
    number: int
    text: str
    columns: tuple[str, ...]
    collection: str              # MongoDB collection the pipeline runs against
    expected_rows: int | None = None
    note: str = ""
    sort_by: tuple[str, ...] = field(default=())

    @property
    def slug(self) -> str:
        return f"q{self.number:02d}"

    def sql(self) -> str:
        return (SQL_DIR / f"{self.slug}.sql").read_text().strip()

    def pipeline(self) -> list[dict]:
        return json.loads((MONGO_DIR / f"{self.slug}.json").read_text())

    def sort_key(self, row: dict):
        keys = self.sort_by or self.columns
        return tuple(("", v) if v is None else (str(type(v)), v) for v in (row.get(k) for k in keys))


QUESTIONS: tuple[Question, ...] = (
    Question(
        1, "Retrieve the list of countries that have won at least one World Cup.",
        ("country",), "countries", expected_rows=8,
    ),
    Question(
        2, "Retrieve the list of managers and their countries where the same manager has won at "
           "least two World Cups.",
        ("manager", "country", "titles"), "countries", expected_rows=1,
    ),
    Question(
        3, "List the players (First name, Last name, Country) who are captains of their national teams.",
        ("first_name", "last_name", "country"), "countries", expected_rows=32,
        note="One captain per country: a few teams were led by different players across matches, so "
             "the captain of the country's first match is used.",
    ),
    Question(
        4, "List the captains along with their country's population.",
        ("captain", "country", "population"), "countries", expected_rows=32,
    ),
    Question(
        5, "Retrieve the list of matches that ended in a draw, showing Team1, Team2, and the score.",
        ("team1", "team2", "score"), "stadiums", expected_rows=15,
        note="A match decided on penalties is a draw: the shoot-out score is not part of the result.",
    ),
    Question(
        6, "Retrieve the list of matches where a team scored 4 or more goals, showing the stadium "
           "and host city.",
        ("team1", "team2", "score", "stadium", "host_city"), "stadiums", expected_rows=7,
        note="7 rows, not 6: one match is played at a venue the raw match file calls 'Lusail Iconic "
             "Stadium' and the stadium file calls 'Lusail Stadium'. Unnormalised, the join drops it.",
    ),
    Question(
        7, "List each stadium and the number of matches hosted there.",
        ("stadium", "matches_hosted"), "stadiums", expected_rows=8,
    ),
    Question(
        8, "Retrieve the list of players who received at least one red card, including their name "
           "and country.",
        ("player", "country", "red_cards"), "countries", expected_rows=4,
    ),
    Question(
        9, "Retrieve the top scorers (players with the most goals), including their name and country.",
        ("player", "country", "goals"), "countries", expected_rows=1,
        note="Read as 'the players tied at the highest goal tally', which is one player (8 goals). "
             "A fixed LIMIT 10 would answer a different question - the ten highest scorers - and is "
             "reported separately in the results file.",
    ),
    Question(
        10, "List the countries ranked by total goals scored in the tournament (based on match results).",
        ("country", "total_goals"), "stadiums", expected_rows=32,
        note="'Based on match results' means team goals from the scorelines. Summing the players' "
             "individual goal tallies instead gives a different total, because own goals count for "
             "the team but are not credited to any player of that team.",
        sort_by=("country",),
    ),
)

BY_NUMBER = {q.number: q for q in QUESTIONS}
