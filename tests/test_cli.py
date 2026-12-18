import json

from fifa_wc2022.cli import main

RAW = str(__import__("pathlib").Path(__file__).resolve().parents[1] / "data" / "raw")


def test_clean_writes_every_table(tmp_path, capsys):
    assert main(["clean", "--raw", RAW, "--out", str(tmp_path)]) == 0
    written = {p.stem for p in tmp_path.glob("*.csv")}
    assert written == {"matches", "players", "stadiums", "population", "capitals",
                       "winners", "managers", "captains"}


def test_documents_command(tmp_path):
    assert main(["documents", "--raw", RAW, "--out", str(tmp_path)]) == 0
    countries = json.loads((tmp_path / "countries.json").read_text())
    stadiums = json.loads((tmp_path / "stadiums.json").read_text())
    assert len(countries) == 33 and len(stadiums) == 8


def test_run_produces_the_full_output_set(tmp_path):
    out = tmp_path / "outputs"
    assert main(["run", "--raw", RAW, "--out", str(out), "--clean", str(tmp_path / "clean")]) == 0

    results = json.loads((out / "results.json").read_text())
    assert len(results) == 10
    assert all(r["engines_agree"] for r in results)
    assert [r["row_count"] for r in results] == [8, 1, 32, 32, 15, 7, 8, 4, 1, 32]

    assert len(list((out / "queries").glob("q*.json"))) == 10
    assert (out / "documents" / "countries.json").exists()
    report = (out / "RESULTS.md").read_text()
    assert "Kylian Mbappé" in report and "Lusail Stadium" in report

    stats = json.loads((out / "summary.json").read_text())
    assert stats["engines_agree"] == 10 and stats["expected_row_counts_met"] == 10


def test_query_command_prints_both_sides(tmp_path, capsys):
    assert main(["query", "6", "--raw", RAW, "--json", str(tmp_path / "q6.json")]) == 0
    printed = capsys.readouterr().out
    assert "--- SQL ---" in printed and "--- MongoDB" in printed
    both = json.loads((tmp_path / "q6.json").read_text())
    assert both["sql"] == both["mongo"] and len(both["sql"]) == 7


def test_unknown_question_number_is_an_error(tmp_path, capsys):
    assert main(["query", "99", "--raw", RAW]) == 2
