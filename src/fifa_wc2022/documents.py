"""Build the two MongoDB document types from the tidy tables.

COUNTRY nests the squad and the win history inside the country; STADIUM nests the matches inside
the venue. Both are deliberate denormalisations: the questions about players always start from a
country, and the questions about matches always start from a venue, so each document answers its
questions with no join at all.

Two fields are carried that a strict reading of the schema would not have:

* ``players[].Name`` - the player's full name as written in the source. Rebuilding it in a query
  with ``$concat: [Fname, " ", Lname]`` puts a trailing space on single-name players
  (Richarlison, Fred, Rodrygo), so the joined form is stored once instead.
* ``matches[].Match.Score`` - the ``"2-1"`` string. Formatting it per query would need
  ``$toString``, which is not available on every MongoDB-compatible backend.

Fields the schema asks for that the public source data does not contain (``Height``, ``DOB``) are
present and null rather than silently dropped, so the shape still matches the brief.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from .clean import Tables


def build_countries(tables: Tables) -> list[dict]:
    """One document per country: the 32 that played in 2022 plus any past winner that did not.

    Italy have won four World Cups but did not qualify for 2022, so their document carries a win
    history and an empty squad. Dropping them would make Q1 wrong.
    """
    participants = set(tables.matches["home_team"]) | set(tables.matches["away_team"])
    countries = sorted(participants | set(tables.winners["winner_country"]))

    population = dict(zip(tables.population["country"], tables.population["population"], strict=False))
    capitals = dict(zip(tables.capitals["country"], tables.capitals["capital"], strict=False))
    captains = dict(zip(tables.captains["country"], tables.captains["captain"], strict=False))

    managers_2022: dict[str, str] = {}
    for _, row in tables.matches.iterrows():
        managers_2022.setdefault(row["home_team"], row["home_manager"])
        managers_2022.setdefault(row["away_team"], row["away_manager"])

    docs = []
    for country in countries:
        squad = tables.players[tables.players["country"] == country]
        captain = captains.get(country)
        players = [
            {
                "Name": row["player"],
                "Fname": row["first_name"],
                "Lname": row["last_name"],
                "Height": None,                      # not present in the public dataset
                "DOB": None,                         # only the birth year is published
                "Birth_year": None if pd.isna(row["birth_year"]) else int(row["birth_year"]),
                "is_Captain": row["player"] == captain,
                "Position": row["position"],
                "Club": row["club"],
                "no_Yellow_cards": int(row["yellow_cards"]),
                "no_Red_cards": int(row["red_cards"]),
                "no_Goals": int(row["goals"]),
                "no_Assists": int(row["assists"]),
            }
            for _, row in squad.iterrows()
        ]
        wins = tables.winners[tables.winners["winner_country"] == country]
        won_managers = tables.managers[tables.managers["winner_country"] == country]
        pop = population.get(country)
        docs.append({
            "Cname": country,
            "Capital": capitals.get(country),
            "Population": None if pop is None or pd.isna(pop) else int(pop),
            "Manager": managers_2022.get(country),
            "players": players,
            "win_history": [{"Year": int(r["year"]), "Host": r["host"]} for _, r in wins.iterrows()],
            "winning_managers": [
                {"Manager": r["manager_name"], "Year": int(r["year"])} for _, r in won_managers.iterrows()
            ],
        })
    return docs


def build_stadiums(tables: Tables) -> list[dict]:
    """One document per venue, with every match played there nested inside it."""
    docs = []
    for _, stadium in tables.stadiums.iterrows():
        played = tables.matches[tables.matches["venue"] == stadium["venue"]]
        matches = [
            {
                "Match": {
                    "Team1": row["home_team"],
                    "Team2": row["away_team"],
                    "Team1Score": int(row["home_goals"]),
                    "Team2Score": int(row["away_goals"]),
                    "Score": row["score"],
                    "Date": row["match_date"],
                    "Penalty_shootout": bool(row["penalty_shootout"]),
                    # Same two scorelines pivoted to one entry per side. SQL reshapes this at
                    # query time with UNION ALL (see sql/q10.sql); a document store is expected
                    # to store the shape its queries need, so Q10 just unwinds this array.
                    "Teams": [
                        {"Country": row["home_team"], "Goals": int(row["home_goals"])},
                        {"Country": row["away_team"], "Goals": int(row["away_goals"])},
                    ],
                }
            }
            for _, row in played.sort_values("match_id").iterrows()
        ]
        docs.append({"Stadium": stadium["venue"], "city": stadium["host_city"], "matches": matches})
    return docs


def write_documents(countries: list[dict], stadiums: list[dict], out_dir: str | Path) -> dict[str, Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {"countries": out_dir / "countries.json", "stadiums": out_dir / "stadiums.json"}
    for key, docs in (("countries", countries), ("stadiums", stadiums)):
        paths[key].write_text(json.dumps(docs, indent=2, ensure_ascii=False))
    return paths


def check(countries: list[dict], stadiums: list[dict], tables: Tables) -> list[str]:
    """Consistency checks between the documents and the tables they were built from."""
    problems = []
    nested_players = sum(len(c["players"]) for c in countries)
    if nested_players != len(tables.players):
        problems.append(f"{nested_players} players nested in countries, {len(tables.players)} in the table")

    nested_matches = sum(len(s["matches"]) for s in stadiums)
    if nested_matches != len(tables.matches):
        problems.append(f"{nested_matches} matches nested in stadiums, {len(tables.matches)} in the table")

    captains_flagged = sum(1 for c in countries for p in c["players"] if p["is_Captain"])
    if captains_flagged != len(tables.captains):
        problems.append(f"{captains_flagged} captains flagged, expected {len(tables.captains)}")

    for country in countries:
        if country["players"] and country["Population"] is None:
            problems.append(f"{country['Cname']} played in 2022 but has no population")
    return problems
