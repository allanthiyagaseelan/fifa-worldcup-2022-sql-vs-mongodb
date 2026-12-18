"""The relational side: build the schema, load the tidy tables, run the ten SQL files.

SQLite is the default because it needs no server, so a reviewer can clone the repository and get
the full set of results in seconds. The same statements run unchanged on MySQL - they avoid
vendor-specific functions - and ``--mysql-uri`` switches to a real server via SQLAlchemy.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

from .clean import Tables

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "sql" / "schema.sql"

#: Column subset loaded into each table. Insertion order matters: `matches` has a foreign key to
#: `stadiums`, so the lookup tables are loaded first.
TABLE_COLUMNS = {
    "stadiums": ["venue", "host_city"],
    "population": ["country", "population"],
    "capitals": ["country", "capital"],
    "winners": ["year", "winner_country", "host"],
    "managers": ["year", "manager_name", "winner_country"],
    "captains": ["country", "captain", "first_name", "last_name"],
    "matches": ["match_id", "match_date", "kickoff", "home_team", "away_team", "home_goals",
                "away_goals", "score", "penalty_shootout", "venue", "attendance",
                "home_captain", "away_captain", "home_manager", "away_manager"],
    "players": ["player", "first_name", "last_name", "country", "club", "position",
                "birth_year", "matches_played", "minutes", "goals", "assists",
                "yellow_cards", "red_cards"],
}


def _plain_python(frame: pd.DataFrame) -> pd.DataFrame:
    """Convert pandas' nullable dtypes to plain Python values.

    ``Int64`` columns such as ``attendance`` hold ``pd.NA`` and numpy scalars, neither of which the
    sqlite3 driver can bind. This turns missing values into ``None`` and numpy scalars into ints.
    """
    out = frame.astype(object)
    for col in out.columns:
        out[col] = [
            None if v is None or (not isinstance(v, (str, bytes)) and pd.isna(v))
            else (v.item() if hasattr(v, "item") else v)
            for v in out[col]
        ]
    return out


class RelationalStore:
    """A loaded relational database. Use as a context manager."""

    def __init__(self, uri: str | None = None, path: str | Path = ":memory:"):
        self.uri = uri
        if uri:
            from sqlalchemy import create_engine

            self._engine = create_engine(uri)
            self._conn = self._engine.connect()
        else:
            self._conn = sqlite3.connect(str(path))
            self._conn.execute("PRAGMA foreign_keys = ON")

    # ------------------------------------------------------------------ loading
    def create_schema(self) -> None:
        statements = [s.strip() for s in SCHEMA_PATH.read_text().split(";") if s.strip()]
        for statement in statements:
            if self.uri:
                from sqlalchemy import text

                self._conn.execute(text(statement))
            else:
                self._conn.execute(statement)
        self.commit()

    def load(self, tables: Tables) -> dict[str, int]:
        counts = {}
        for name, columns in TABLE_COLUMNS.items():
            frame = _plain_python(getattr(tables, name)[columns])
            frame.to_sql(name, self._engine if self.uri else self._conn,
                         if_exists="append", index=False)
            counts[name] = len(frame)
        self.commit()
        return counts

    def commit(self) -> None:
        self._conn.commit()

    # ------------------------------------------------------------------ querying
    def query(self, sql: str) -> list[dict]:
        if self.uri:
            from sqlalchemy import text

            result = self._conn.execute(text(sql))
            return [dict(row) for row in result.mappings()]
        with closing(self._conn.cursor()) as cur:
            cur.execute(sql)
            columns = [d[0] for d in cur.description]
            return [dict(zip(columns, row, strict=True)) for row in cur.fetchall()]

    def table(self, name: str) -> pd.DataFrame:
        return pd.read_sql_query(f"SELECT * FROM {name}", self._conn)  # noqa: S608 - fixed names

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> RelationalStore:
        return self

    def __exit__(self, *exc) -> None:
        self.close()


def build(tables: Tables, uri: str | None = None, path: str | Path = ":memory:") -> RelationalStore:
    """Create the schema and load it in one call."""
    store = RelationalStore(uri=uri, path=path)
    store.create_schema()
    store.load(tables)
    return store
