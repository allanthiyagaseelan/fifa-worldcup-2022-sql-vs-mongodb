"""The ten questions: both engines must agree, and the answers must be the right ones."""

import pandas as pd
import pytest

from fifa_wc2022.clean import load_raw, normalize_venue, parse_score
from fifa_wc2022.compare import run_all, run_question, summary
from fifa_wc2022.queries import BY_NUMBER, QUESTIONS


@pytest.fixture(scope="session")
def results(sql_store, doc_store):
    return run_all(sql_store, doc_store)


def test_both_engines_agree_on_every_question(results):
    disagreements = summary(results)["disagreements"]
    assert disagreements == {}


@pytest.mark.parametrize("question", QUESTIONS, ids=lambda q: q.slug)
def test_expected_row_counts(question, sql_store, doc_store):
    result = run_question(question, sql_store, doc_store)
    assert result.row_count == question.expected_rows


def rows(number, sql_store, doc_store):
    return run_question(BY_NUMBER[number], sql_store, doc_store).sql_rows


def test_q1_champions(sql_store, doc_store):
    assert [r["country"] for r in rows(1, sql_store, doc_store)] == [
        "Argentina", "Brazil", "England", "France", "Germany", "Italy", "Spain", "Uruguay"]


def test_q2_only_manager_with_two_titles(sql_store, doc_store):
    assert rows(2, sql_store, doc_store) == [{"manager": "Vittorio Pozzo", "country": "Italy", "titles": 2}]


def test_q5_draws_include_matches_decided_on_penalties(sql_store, doc_store):
    draws = rows(5, sql_store, doc_store)
    assert len(draws) == 15
    assert all(r["score"].split("-")[0] == r["score"].split("-")[1] for r in draws)
    assert {"Argentina", "France"} <= {r["team1"] for r in draws} | {r["team2"] for r in draws}


def test_q7_matches_hosted_sums_to_the_tournament(sql_store, doc_store):
    hosted = rows(7, sql_store, doc_store)
    assert sum(r["matches_hosted"] for r in hosted) == 64
    assert hosted[0] == {"stadium": "Lusail Stadium", "matches_hosted": 10}


def test_q9_golden_boot(sql_store, doc_store):
    top = rows(9, sql_store, doc_store)
    assert top == [{"player": "Kylian Mbappé", "country": "France", "goals": 8}]


def test_q10_totals_match_the_tournament(sql_store, doc_store):
    ranked = rows(10, sql_store, doc_store)
    assert sum(r["total_goals"] for r in ranked) == 172
    assert max(ranked, key=lambda r: r["total_goals"])["country"] == "France"


def test_q6_loses_a_row_without_venue_normalisation(tables):
    """Regression test for the bug this project exists to document.

    The raw match file calls one venue 'Lusail Iconic Stadium' and the stadium file calls it
    'Lusail Stadium'. Joining on the raw names silently drops a 4+ goal match: 6 rows, not 7.
    """
    raw = load_raw(__import__("pathlib").Path(__file__).resolve().parents[1] / "data" / "raw")
    matches = raw["matches"].copy()
    goals = matches["score"].map(parse_score)
    matches["home_goals"] = [g[0] for g in goals]
    matches["away_goals"] = [g[1] for g in goals]
    high = matches[(matches["home_goals"] >= 4) | (matches["away_goals"] >= 4)]

    assert len(high) == 7
    naive_join = high.merge(raw["stadiums"], on="venue")
    assert len(naive_join) == 6, "the raw names used to join cleanly - the bug is gone?"

    fixed = high.assign(venue=high["venue"].map(normalize_venue))
    stadiums = raw["stadiums"].assign(venue=raw["stadiums"]["venue"].map(normalize_venue))
    assert len(fixed.merge(stadiums, on="venue")) == 7


def test_team_goals_exceed_player_goals_by_the_own_goals(tables):
    """Match results give 172 goals; summing players' tallies gives 170.

    An own goal counts for the team in the scoreline but is credited to the opposing player, so
    the two totals cannot be used interchangeably - which is why Q10 reads 'match results'.
    """
    per_team = pd.concat([
        tables.matches[["home_team", "home_goals"]].rename(columns={"home_team": "c", "home_goals": "g"}),
        tables.matches[["away_team", "away_goals"]].rename(columns={"away_team": "c", "away_goals": "g"}),
    ]).groupby("c")["g"].sum()
    per_player = tables.players.groupby("country")["goals"].sum()

    assert per_team.sum() == 172
    assert per_player.sum() == 170
    gap = (per_team - per_player.reindex(per_team.index).fillna(0)).astype(int)
    assert sorted(gap[gap != 0].index) == ["Australia", "Canada"]
