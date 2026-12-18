"""Run every question on both engines and check that the two answers agree.

This is the part that makes the project more than ten queries twice over. The SQL statement and
the aggregation pipeline are written independently against two different data models; if both
return the same rows, each is evidence for the other. When they disagree, the disagreement is
either a bug in a query or - as happened with the stadium names - a real problem in the data.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

from .documentstore import DocumentStore
from .queries import QUESTIONS, Question
from .relational import RelationalStore


def _scalar(value):
    """Make values from the two drivers comparable: 1 == True, 3 == 3.0, NaN == None."""
    if value is None:
        return None
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, float):
        if math.isnan(value):
            return None
        return int(value) if value.is_integer() else round(value, 6)
    if isinstance(value, int):
        return value
    return str(value).strip()


def normalize(rows: list[dict], question: Question) -> list[dict]:
    """Keep the question's columns and canonicalise values, preserving the query's own ordering.

    Row order is part of several answers ("ranked by total goals", "most matches hosted"), so it is
    kept here and set aside only when the two engines are compared.
    """
    return [{col: _scalar(row.get(col)) for col in question.columns} for row in rows]


def _unordered(rows: list[dict], question: Question) -> list[dict]:
    return sorted(rows, key=question.sort_key)


@dataclass
class Result:
    question: Question
    sql_rows: list[dict]
    mongo_rows: list[dict]
    differences: list[str] = field(default_factory=list)

    @property
    def agree(self) -> bool:
        return not self.differences

    @property
    def row_count(self) -> int:
        return len(self.sql_rows)

    @property
    def expected_ok(self) -> bool | None:
        if self.question.expected_rows is None:
            return None
        return self.row_count == self.question.expected_rows


def _diff(sql_rows: list[dict], mongo_rows: list[dict], question: Question) -> list[str]:
    """Compare the two answers as sets of rows, then as sequences."""
    problems = []
    if len(sql_rows) != len(mongo_rows):
        problems.append(f"row count differs: SQL {len(sql_rows)}, MongoDB {len(mongo_rows)}")
    only_sql = [r for r in sql_rows if r not in mongo_rows]
    only_mongo = [r for r in mongo_rows if r not in sql_rows]
    for row in only_sql[:5]:
        problems.append(f"only in SQL: {row}")
    for row in only_mongo[:5]:
        problems.append(f"only in MongoDB: {row}")
    if not problems and _unordered(sql_rows, question) != _unordered(mongo_rows, question):
        problems.append("same rows, different multiplicities")
    return problems


def run_question(question: Question, sql_store: RelationalStore, doc_store: DocumentStore) -> Result:
    sql_rows = normalize(sql_store.query(question.sql()), question)
    mongo_rows = normalize(doc_store.aggregate(question.collection, question.pipeline()), question)
    return Result(question, sql_rows, mongo_rows, _diff(sql_rows, mongo_rows, question))


def run_all(sql_store: RelationalStore, doc_store: DocumentStore) -> list[Result]:
    return [run_question(q, sql_store, doc_store) for q in QUESTIONS]


def summary(results: list[Result]) -> dict:
    return {
        "questions": len(results),
        "engines_agree": sum(1 for r in results if r.agree),
        "expected_row_counts_met": sum(1 for r in results if r.expected_ok),
        "disagreements": {r.question.number: r.differences for r in results if not r.agree},
    }


def write_results(results: list[Result], out_dir: str | Path) -> Path:
    """Write per-question JSON, a combined JSON and a readable Markdown report."""
    out_dir = Path(out_dir)
    (out_dir / "queries").mkdir(parents=True, exist_ok=True)

    combined = []
    for result in results:
        q = result.question
        payload = {
            "question": q.number,
            "text": q.text,
            "collection": q.collection,
            "note": q.note,
            "row_count": result.row_count,
            "expected_rows": q.expected_rows,
            "engines_agree": result.agree,
            "differences": result.differences,
            "sql": q.sql(),
            "mongo_pipeline": q.pipeline(),
            "rows": result.sql_rows,
        }
        (out_dir / "queries" / f"{q.slug}.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False))
        combined.append(payload)

    (out_dir / "results.json").write_text(json.dumps(combined, indent=2, ensure_ascii=False))
    report = out_dir / "RESULTS.md"
    report.write_text(_markdown(results))
    return report


def _table(rows: list[dict], columns: tuple[str, ...], limit: int = 15) -> str:
    head = "| " + " | ".join(columns) + " |"
    rule = "|" + "|".join("---" for _ in columns) + "|"
    body = [
        "| " + " | ".join("" if row.get(c) is None else str(row.get(c)) for c in columns) + " |"
        for row in rows[:limit]
    ]
    if len(rows) > limit:
        body.append(f"| _… {len(rows) - limit} more rows_ |" + " |" * (len(columns) - 1))
    return "\n".join([head, rule, *body])


def _markdown(results: list[Result]) -> str:
    agree = sum(1 for r in results if r.agree)
    lines = [
        "# Query results",
        "",
        "Generated by `fifa run` - do not edit by hand.",
        "",
        f"Both engines were asked all {len(results)} questions and returned the same rows for "
        f"**{agree} of {len(results)}**.",
        "",
        "| # | Question | Rows | Engines agree |",
        "|---|---|---:|---|",
    ]
    for r in results:
        lines.append(f"| {r.question.number} | {r.question.text} | {r.row_count} | "
                     f"{'yes' if r.agree else 'NO'} |")
    lines.append("")
    for r in results:
        q = r.question
        lines += [f"## {q.number}. {q.text}", ""]
        if q.note:
            lines += [f"> {q.note}", ""]
        lines += [f"**{r.row_count} rows.** SQL and MongoDB "
                  + ("agree." if r.agree else "**disagree**: " + "; ".join(r.differences)), ""]
        lines += ["```sql", q.sql(), "```", ""]
        lines += [f"```js\n// collection: {q.collection}\ndb.{q.collection}.aggregate(",
                  json.dumps(q.pipeline(), indent=2), ")\n```", ""]
        lines += [_table(r.sql_rows, q.columns), ""]
    return "\n".join(lines)
