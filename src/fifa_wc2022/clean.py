"""Turn the raw Kaggle / Wikipedia CSVs into tidy tables the two databases share.

Everything the relational and document models need is produced here, so the only difference
between the two pipelines downstream is *shape*, never the underlying values. That is what makes
the cross-engine comparison in :mod:`fifa_wc2022.compare` meaningful.

Cleaning rules, all of them driven by something actually wrong in the raw files:

1. ``score`` uses an en-dash (``0–2``) and wraps penalty shoot-outs as ``(4) 1–1 (2)``. A shoot-out
   match *is* a draw in the match result, so the bracketed shoot-out score is dropped and the
   90/120-minute score kept. Goals are parsed into integer columns rather than left as text.
2. Country names differ between files: ``IR Iran`` / ``Korea Republic`` in the match and player
   data, ``Iran`` / ``South Korea`` in the population and capital data. Joins silently lose rows
   without this.
3. Stadium names differ too: the match data says ``Lusail Iconic Stadium`` and
   ``Ahmed bin Ali Stadium``, the stadium file says ``Lusail Stadium`` and ``Ahmad Bin Ali
   Stadium``. This is the bug behind the 6-vs-7 row discrepancy described in the README.
4. Several files are UTF-8 with a BOM, which turns the first header into ``\\ufeffcountry``, and
   some values carry trailing spaces (``"Brazil "``).
5. Player names arrive as one field and the document schema wants first/last name separately.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

COUNTRY_ALIASES = {
    "IR Iran": "Iran",
    "Korea Republic": "South Korea",
    "USA": "United States",
    "Republic of Korea": "South Korea",
}

VENUE_ALIASES = {
    "Lusail Iconic Stadium": "Lusail Stadium",
    "Ahmed bin Ali Stadium": "Ahmad Bin Ali Stadium",
    "Ahmed Bin Ali Stadium": "Ahmad Bin Ali Stadium",
}

POSITIONS = {"GK": "Goalkeeper", "DF": "Defender", "MF": "Midfielder", "FW": "Forward"}

#: ``(4) 1–1 (2)`` -> home 1, away 1. The bracketed numbers are the penalty shoot-out.
SCORE = re.compile(r"^\s*(?:\((?P<hp>\d+)\)\s*)?(?P<h>\d+)\s*[–\-−]\s*(?P<a>\d+)(?:\s*\((?P<ap>\d+)\))?\s*$")

RAW_FILES = {
    "matches": "data.csv",
    "players": "player_stats.csv",
    "stadiums": "stadiums.csv",
    "population": "country_population.csv",
    "capitals": "country_capitals.csv",
    "winners": "world_cup_winners.csv",
    "managers": "winning_managers.csv",
}


@dataclass
class Tables:
    """The tidy tables. Column names are the ones used by the SQL schema."""

    matches: pd.DataFrame      # match_id, home_team, away_team, home_goals, away_goals, score, venue, ...
    players: pd.DataFrame      # player, first_name, last_name, country, club, position, goals, ...
    stadiums: pd.DataFrame     # venue, host_city
    population: pd.DataFrame   # country, population
    capitals: pd.DataFrame     # country, capital
    winners: pd.DataFrame      # year, winner_country, host
    managers: pd.DataFrame     # year, manager_name, winner_country
    captains: pd.DataFrame     # country, captain  (derived: one row per 2022 team)

    def as_dict(self) -> dict[str, pd.DataFrame]:
        return {f: getattr(self, f) for f in self.__dataclass_fields__}


def parse_score(value: str) -> tuple[int, int]:
    """``"(4) 1–1 (2)"`` -> ``(1, 1)``. Raises ``ValueError`` on anything unparseable."""
    match = SCORE.match(str(value))
    if not match:
        raise ValueError(f"cannot parse score {value!r}")
    return int(match["h"]), int(match["a"])


def went_to_penalties(value: str) -> bool:
    match = SCORE.match(str(value))
    return bool(match and match["hp"] is not None)


def _read(path: Path) -> pd.DataFrame:
    """Read a CSV, strip the BOM from the header and whitespace from every text value."""
    df = pd.read_csv(path, encoding="utf-8-sig")
    df.columns = [str(c).strip().lstrip("\ufeff") for c in df.columns]
    for col in df.columns:
        if df[col].dtype == object:
            df[col] = df[col].astype(object).map(lambda v: v.strip() if isinstance(v, str) else v)
    return df


def normalize_country(name):
    if not isinstance(name, str):
        return name
    return COUNTRY_ALIASES.get(name.strip(), name.strip())


def normalize_venue(name):
    if not isinstance(name, str):
        return name
    return VENUE_ALIASES.get(name.strip(), name.strip())


def split_name(full_name: str) -> tuple[str, str]:
    """``"Lionel Messi"`` -> ``("Lionel", "Messi")``; a single-token name becomes the first name."""
    parts = str(full_name).split()
    if len(parts) == 1:
        return parts[0], ""
    return " ".join(parts[:-1]), parts[-1]


def _clean_matches(raw: pd.DataFrame) -> pd.DataFrame:
    goals = raw["score"].map(parse_score)
    out = pd.DataFrame({
        "match_id": raw["match"].astype(int),
        "match_date": pd.to_datetime(raw["match_time"]).dt.strftime("%Y-%m-%d"),
        "kickoff": pd.to_datetime(raw["match_time"]).dt.strftime("%Y-%m-%d %H:%M"),
        "home_team": raw["home_team"].map(normalize_country),
        "away_team": raw["away_team"].map(normalize_country),
        "home_goals": [g[0] for g in goals],
        "away_goals": [g[1] for g in goals],
        "penalty_shootout": raw["score"].map(went_to_penalties),
        "venue": raw["venue"].map(normalize_venue),
        "attendance": pd.to_numeric(raw["attendance"], errors="coerce").astype("Int64"),
        "home_captain": raw["home_captain"],
        "away_captain": raw["away_captain"],
        "home_manager": raw["home_manager"],
        "away_manager": raw["away_manager"],
    })
    out["score"] = out["home_goals"].astype(str) + "-" + out["away_goals"].astype(str)
    return out


def _clean_players(raw: pd.DataFrame) -> pd.DataFrame:
    names = raw["player"].map(split_name)
    return pd.DataFrame({
        "player": raw["player"],
        "first_name": [n[0] for n in names],
        "last_name": [n[1] for n in names],
        "country": raw["team"].map(normalize_country),
        "club": raw["club"],
        "position_code": raw["position"],
        "position": raw["position"].map(lambda p: POSITIONS.get(str(p), str(p))),
        "birth_year": pd.to_numeric(raw["birth_year"], errors="coerce").astype("Int64"),
        "matches_played": pd.to_numeric(raw["games"], errors="coerce").fillna(0).astype(int),
        "minutes": pd.to_numeric(raw["minutes"], errors="coerce").fillna(0).astype(int),
        "goals": pd.to_numeric(raw["goals"], errors="coerce").fillna(0).astype(int),
        "assists": pd.to_numeric(raw["assists"], errors="coerce").fillna(0).astype(int),
        "yellow_cards": pd.to_numeric(raw["cards_yellow"], errors="coerce").fillna(0).astype(int),
        "red_cards": pd.to_numeric(raw["cards_red"], errors="coerce").fillna(0).astype(int),
    })


def _captains(matches: pd.DataFrame) -> pd.DataFrame:
    """One captain per country. A country can field more than one captain across the tournament;
    the first appearance wins, which is what the original MySQL ``INSERT IGNORE`` did."""
    home = matches[["home_team", "home_captain"]].rename(columns={"home_team": "country", "home_captain": "captain"})
    away = matches[["away_team", "away_captain"]].rename(columns={"away_team": "country", "away_captain": "captain"})
    both = pd.concat([home, away]).dropna()
    out = both.drop_duplicates("country").sort_values("country").reset_index(drop=True)
    names = out["captain"].map(split_name)
    out["first_name"] = [n[0] for n in names]
    out["last_name"] = [n[1] for n in names]
    return out[["country", "captain", "first_name", "last_name"]]


def load_raw(raw_dir: str | Path) -> dict[str, pd.DataFrame]:
    raw_dir = Path(raw_dir)
    missing = [f for f in RAW_FILES.values() if not (raw_dir / f).exists()]
    if missing:
        raise FileNotFoundError(f"missing raw file(s) in {raw_dir}: {missing}")
    return {key: _read(raw_dir / name) for key, name in RAW_FILES.items()}


def build_tables(raw_dir: str | Path) -> Tables:
    """Read the raw CSVs and return the tidy tables."""
    raw = load_raw(raw_dir)
    matches = _clean_matches(raw["matches"])
    players = _clean_players(raw["players"])

    stadiums = raw["stadiums"].rename(columns={"host_city": "host_city"}).copy()
    stadiums["venue"] = stadiums["venue"].map(normalize_venue)

    population = raw["population"].copy()
    population["country"] = population["country"].map(normalize_country)
    population["population"] = pd.to_numeric(population["population"], errors="coerce").astype("Int64")

    capitals = raw["capitals"].copy()
    capitals["country"] = capitals["country"].map(normalize_country)

    winners = raw["winners"].copy()
    winners["winner_country"] = winners["winner_country"].map(normalize_country)
    winners["host"] = winners["host"].map(lambda v: v.strip() if isinstance(v, str) else v)
    winners["year"] = winners["year"].astype(int)

    managers = raw["managers"].copy()
    managers["winner_country"] = managers["winner_country"].map(normalize_country)
    managers["year"] = managers["year"].astype(int)

    return Tables(matches=matches, players=players, stadiums=stadiums, population=population,
                  capitals=capitals, winners=winners, managers=managers, captains=_captains(matches))


def check(tables: Tables) -> list[str]:
    """Referential checks. Returns a list of human-readable problems (empty when all is well)."""
    problems = []
    teams = set(tables.matches["home_team"]) | set(tables.matches["away_team"])

    unknown_venues = set(tables.matches["venue"]) - set(tables.stadiums["venue"])
    if unknown_venues:
        problems.append(f"matches reference venues missing from stadiums.csv: {sorted(unknown_venues)}")

    for name, frame, col in [("population", tables.population, "country"), ("capitals", tables.capitals, "country")]:
        missing = teams - set(frame[col])
        if missing:
            problems.append(f"{name} has no row for: {sorted(missing)}")

    orphan_players = set(tables.players["country"]) - teams
    if orphan_players:
        problems.append(f"players belong to non-participating countries: {sorted(orphan_players)}")

    if len(tables.matches) != 64:
        problems.append(f"expected 64 matches, found {len(tables.matches)}")
    if len(teams) != 32:
        problems.append(f"expected 32 teams, found {len(teams)}")
    return problems


def write_clean(tables: Tables, out_dir: str | Path) -> dict[str, Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, frame in tables.as_dict().items():
        paths[name] = out_dir / f"{name}.csv"
        frame.to_csv(paths[name], index=False)
    return paths
