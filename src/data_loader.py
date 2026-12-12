"""Keep source IDs stable even when rows are discarded."""
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .config import CSV


@dataclass(frozen=True)
class Record:
    id: int
    question: str
    answer: str


def load_records(path: Path = CSV) -> list[Record]:
    df = pd.read_csv(path, dtype=str, keep_default_na=False, skip_blank_lines=False)
    if not {"question", "answer"} <= set(df):
        raise ValueError("CSV requires question and answer columns.")
    df = df[["question", "answer"]].copy()
    for field in df.columns:
        df[field] = df[field].fillna("").str.replace(r"\s+", " ", regex=True).str.strip()
    df = df[(df != "").all(axis=1)].drop_duplicates()
    if df.empty:
        raise ValueError("No complete FAQ records found.")
    return [Record(i + 1, q, a) for i, q, a in df.itertuples(name=None)]


def documents(record: Record, tokenizer, max_length: int):
    """Index the question alone and overlapping answer spans with their question."""
    yield record.question
    prefix = record.question + " "
    room = max_length - len(tokenizer.encode(prefix)) - 2
    if room < 32:
        raise ValueError(f"FAQ {record.id} question is too long for the embedding model.")
    offsets = tokenizer(record.answer, add_special_tokens=False, return_offsets_mapping=True, verbose=False)[
        "offset_mapping"
    ]
    for start in range(0, len(offsets), room - 24):
        end = min(len(offsets), start + room)
        yield prefix + record.answer[offsets[start][0]:offsets[end - 1][1]]
        if end == len(offsets):
            break
