"""Command line: ``fifa <command>``.

    fifa clean      raw CSVs            -> tidy tables + data-quality report
    fifa documents  tidy tables         -> countries.json / stadiums.json
    fifa run        both databases      -> all ten questions, cross-checked, written to outputs/
    fifa query 6    one question        -> its rows from both engines, side by side
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .clean import build_tables, write_clean
from .clean import check as check_tables
from .compare import run_all, run_question, summary, write_results
from .documents import build_countries, build_stadiums, write_documents
from .documents import check as check_documents
from .documentstore import build as build_documents_db
from .queries import BY_NUMBER, QUESTIONS
from .relational import build as build_relational

DEFAULT_RAW = "data/raw"
DEFAULT_CLEAN = "data/clean"
DEFAULT_OUT = "outputs"


def _tables(args):
    tables = build_tables(args.raw)
    problems = check_tables(tables)
    for problem in problems:
        print(f"  data warning: {problem}", file=sys.stderr)
    return tables


def cmd_clean(args) -> int:
    tables = _tables(args)
    paths = write_clean(tables, args.out)
    for name, path in paths.items():
        print(f"{name:>12}: {len(getattr(tables, name)):>4} rows -> {path}")
    return 0


def cmd_documents(args) -> int:
    tables = _tables(args)
    countries = build_countries(tables)
    stadiums = build_stadiums(tables)
    for problem in check_documents(countries, stadiums, tables):
        print(f"  document warning: {problem}", file=sys.stderr)
    paths = write_documents(countries, stadiums, args.out)
    print(f"   countries: {len(countries):>4} documents, "
          f"{sum(len(c['players']) for c in countries)} nested players -> {paths['countries']}")
    print(f"    stadiums: {len(stadiums):>4} documents, "
          f"{sum(len(s['matches']) for s in stadiums)} nested matches -> {paths['stadiums']}")
    return 0


def cmd_run(args) -> int:
    tables = _tables(args)
    countries, stadiums = build_countries(tables), build_stadiums(tables)
    for problem in check_documents(countries, stadiums, tables):
        print(f"  document warning: {problem}", file=sys.stderr)

    with build_relational(tables, uri=args.mysql_uri) as sql_store, \
            build_documents_db(countries, stadiums, uri=args.mongo_uri) as doc_store:
        print(f"relational backend: {'mysql' if args.mysql_uri else 'sqlite'}   "
              f"document backend: {doc_store.backend}\n")
        results = run_all(sql_store, doc_store)

        width = max(len(q.text) for q in QUESTIONS)
        for result in results:
            flag = "ok " if result.agree else "DIFF"
            expected = "" if result.expected_ok is None else (
                "" if result.expected_ok else f"  (expected {result.question.expected_rows})")
            print(f"{result.question.number:>2}. {result.question.text:<{width}}  "
                  f"{result.row_count:>3} rows  [{flag}]{expected}")

        out = Path(args.out)
        write_documents(countries, stadiums, out / "documents")
        write_clean(tables, args.clean)
        report = write_results(results, out)

    stats = summary(results)
    (Path(args.out) / "summary.json").write_text(json.dumps(stats, indent=2))
    print(f"\nEngines agree on {stats['engines_agree']}/{stats['questions']} questions. "
          f"Wrote {report} and {args.out}/queries/.")
    return 0 if stats["engines_agree"] == stats["questions"] else 1


def cmd_query(args) -> int:
    question = BY_NUMBER.get(args.number)
    if question is None:
        print(f"no question {args.number}; choose 1-{len(QUESTIONS)}", file=sys.stderr)
        return 2
    tables = _tables(args)
    countries, stadiums = build_countries(tables), build_stadiums(tables)
    with build_relational(tables, uri=args.mysql_uri) as sql_store, \
            build_documents_db(countries, stadiums, uri=args.mongo_uri) as doc_store:
        result = run_question(question, sql_store, doc_store)
        print(f"Q{question.number}. {question.text}")
        if question.note:
            print(f"    note: {question.note}")
        print(f"\n--- SQL ---\n{question.sql()}")
        print(f"\n--- MongoDB ({question.collection}) ---")
        print(json.dumps(question.pipeline(), indent=2))
        print(f"\n--- {result.row_count} rows ---")
        for row in result.sql_rows:
            print("  " + "  ".join(f"{k}={row[k]}" for k in question.columns))
        print("\nEngines agree." if result.agree else "\nDISAGREE: " + "; ".join(result.differences))
        if args.json:
            Path(args.json).write_text(json.dumps(
                {"sql": result.sql_rows, "mongo": result.mongo_rows}, indent=2))
    return 0 if result.agree else 1


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="fifa", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="command", required=True)

    def common(parser, out_default):
        parser.add_argument("--raw", default=DEFAULT_RAW, help="folder with the source CSVs")
        parser.add_argument("--out", default=out_default)

    p = sub.add_parser("clean", help="raw CSVs -> tidy tables")
    common(p, DEFAULT_CLEAN)
    p.set_defaults(func=cmd_clean)

    p = sub.add_parser("documents", help="tidy tables -> MongoDB documents")
    common(p, f"{DEFAULT_OUT}/documents")
    p.set_defaults(func=cmd_documents)

    p = sub.add_parser("run", help="run all ten questions on both engines and compare")
    common(p, DEFAULT_OUT)
    p.add_argument("--clean", default=DEFAULT_CLEAN)
    p.add_argument("--mysql-uri", default=None, help="e.g. mysql+pymysql://user:pw@localhost/fifa_2022")
    p.add_argument("--mongo-uri", default=None, help="e.g. mongodb://localhost:27017")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("query", help="run one question and show both sides")
    p.add_argument("number", type=int)
    common(p, DEFAULT_OUT)
    p.add_argument("--mysql-uri", default=None)
    p.add_argument("--mongo-uri", default=None)
    p.add_argument("--json", default=None, help="also write both engines' rows to this file")
    p.set_defaults(func=cmd_query)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
