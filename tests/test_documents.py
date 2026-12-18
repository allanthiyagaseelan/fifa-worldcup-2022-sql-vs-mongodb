from fifa_wc2022.documents import check


def test_document_counts(documents, tables):
    countries, stadiums = documents
    assert len(stadiums) == 8
    # 32 teams played in 2022; Italy have four titles but did not qualify, so 33 country documents.
    assert len(countries) == 33
    assert check(countries, stadiums, tables) == []


def test_past_winner_that_did_not_qualify_is_kept(documents):
    countries, _ = documents
    italy = next(c for c in countries if c["Cname"] == "Italy")
    assert italy["players"] == []
    assert len(italy["win_history"]) == 4
    # Dropping Italy would make Q1 return 7 instead of 8.
    assert sum(1 for c in countries if c["win_history"]) == 8


def test_every_participant_has_exactly_one_captain(documents):
    countries, _ = documents
    played = [c for c in countries if c["players"]]
    assert len(played) == 32
    for country in played:
        assert sum(1 for p in country["players"] if p["is_Captain"]) == 1


def test_nested_players_carry_the_joined_name(documents):
    """`Name` is stored because $concat on a single-name player leaves a trailing space."""
    countries, _ = documents
    brazil = next(c for c in countries if c["Cname"] == "Brazil")
    single = [p for p in brazil["players"] if p["Lname"] == ""]
    assert single, "Brazil's squad includes single-name players"
    for player in single:
        assert player["Name"] == player["Fname"]
        assert not player["Name"].endswith(" ")


def test_schema_fields_absent_from_the_source_are_null_not_missing(documents):
    countries, _ = documents
    player = next(p for c in countries if c["players"] for p in c["players"])
    assert player["Height"] is None and player["DOB"] is None
    assert set(player) >= {"Fname", "Lname", "Height", "DOB", "is_Captain", "Position",
                           "no_Yellow_cards", "no_Red_cards", "no_Goals", "no_Assists"}


def test_matches_are_nested_once_each(documents, tables):
    _, stadiums = documents
    assert sum(len(s["matches"]) for s in stadiums) == len(tables.matches) == 64
    lusail = next(s for s in stadiums if s["Stadium"] == "Lusail Stadium")
    assert len(lusail["matches"]) == 10
    final = lusail["matches"][-1]["Match"]
    assert {final["Team1"], final["Team2"]} == {"Argentina", "France"}
    assert final["Penalty_shootout"] is True
    assert final["Score"] == "3-3"


def test_per_side_teams_array_matches_the_scoreline(documents):
    _, stadiums = documents
    for stadium in stadiums:
        for entry in stadium["matches"]:
            match = entry["Match"]
            assert [t["Country"] for t in match["Teams"]] == [match["Team1"], match["Team2"]]
            assert [t["Goals"] for t in match["Teams"]] == [match["Team1Score"], match["Team2Score"]]
