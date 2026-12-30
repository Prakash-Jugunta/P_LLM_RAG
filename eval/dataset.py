"""Typed evaluation dataset loader."""

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ExpectedEvidence:
    filename: str
    page: int


@dataclass(frozen=True)
class EvalQuestion:
    id: str
    question: str
    expected_evidence: list[ExpectedEvidence]
    reference_answer: str
    answerable: bool


def load_dataset(path: Path) -> list[EvalQuestion]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    items: list[EvalQuestion] = []
    for row in raw["questions"]:
        evidence = [
            ExpectedEvidence(filename=ev["filename"], page=int(ev["page"]))
            for ev in row.get("expected_evidence", [])
        ]
        items.append(
            EvalQuestion(
                id=row["id"],
                question=row["question"],
                expected_evidence=evidence,
                reference_answer=row.get("reference_answer", ""),
                answerable=bool(row.get("answerable", True)),
            )
        )
    return items
