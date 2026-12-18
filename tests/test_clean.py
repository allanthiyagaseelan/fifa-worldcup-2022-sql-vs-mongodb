import pytest

from fifa_wc2022.clean import (
    build_tables,
    check,
    normalize_country,
    normalize_venue,
    parse_score,
    split_name,
    went_to_penalties,
)


@pytest.mark.parametrize(("raw", "expected"), [
    ("0–2", (0, 2)),          # en-dash, as the source file writes it
    ("6-2", (6, 2)),          # plain hyphen
    ("(4) 1–1 (2)", (1, 1)),  # penalty shoot-out: the result is still a draw
    ("(3) 2–2 (4)", (2, 2)),
    ("  7–0 ", (7, 0)),
])
def test_parse_score(raw, expected):
    assert parse_score(raw) == expected


def test_parse_score_rejects_nonsense():
    with pytest.raises(ValueError, match="cannot parse"):
        parse_score("abandoned")


def test_shootout_detection():
    assert went_to_penalties("(4) 1–1 (2)")
    assert not went_to_penalties("1–1")


def test_country_and_venue_aliases():
    assert normalize_country("IR Iran") == "Iran"
    assert normalize_country("Korea Republic") == "South Korea"
    assert normalize_country("Brazil") == "Brazil"
    assert normalize_country(None) is None
    assert normalize_venue("Lusail Iconic Stadium") == "Lusail Stadium"
    assert normalize_venue("Ahmed bin Ali Stadium") == "Ahmad Bin Ali Stadium"


@pytest.mark.parametrize(("full", "expected"), [
    ("Lionel Messi", ("Lionel", "Messi")),
    ("Richarlison", ("Richarlison", "")),              # single-name players exist
    ("Hassan Al-Haydos", ("Hassan", "Al-Haydos")),
    ("Luka Modric Jr", ("Luka Modric", "Jr")),
])
def test_split_name(full, expected):
    assert split_name(full) == expected


def test_tables_have_the_expected_shape(tables):
    assert len(tables.matches) == 64
    assert len(tables.stadiums) == 8
    assert len(tables.captains) == 32
    assert len(tables.winners) == 22
    assert set(tables.matches["home_team"]) | set(tables.matches["away_team"]) == set(tables.population["country"])


def test_no_referential_problems(tables):
    assert check(tables) == []


def test_every_venue_resolves_after_normalisation(tables):
    """The raw match file and the raw stadium file disagree on two venue names; cleaning fixes it."""
    assert set(tables.matches["venue"]) == set(tables.stadiums["venue"])


def test_goals_are_integers_not_text(tables):
    assert tables.matches["home_goals"].dtype.kind == "i"
    assert tables.matches["home_goals"].sum() + tables.matches["away_goals"].sum() == 172


def test_build_is_deterministic(tables):
    again = build_tables(__import__("pathlib").Path(__file__).resolve().parents[1] / "data" / "raw")
    assert again.matches.equals(tables.matches)
