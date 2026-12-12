"""Local semantic search. An FAQ can win on its question or a long answer chunk."""
import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path

import faiss
import numpy as np
import torch
from sentence_transformers import SentenceTransformer

from .config import CSV, EMBEDDER, INDEX, TOP_K
from .data_loader import Record, documents, load_records


@dataclass(frozen=True)
class Hit:
    record: Record
    score: float


def fingerprint(csv: Path = CSV) -> str:
    return hashlib.sha256(csv.read_bytes() + f"v1:{EMBEDDER}".encode()).hexdigest()


def encoder():
    torch.set_num_threads(min(6, os.cpu_count() or 1))
    try:
        return SentenceTransformer(EMBEDDER, device="cpu", local_files_only=True)
    except OSError:
        return SentenceTransformer(EMBEDDER, device="cpu")


class Search:
    def __init__(self, csv: Path = CSV, folder: Path = INDEX):
        self.records = {r.id: r for r in load_records(csv)}
        self.model = encoder()
        folder.mkdir(exist_ok=True, parents=True)
        index_path = folder / "index.faiss"
        meta_path = folder / "metadata.json"
        digest = fingerprint(csv)
        if meta_path.exists() and index_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            data = index_path.read_bytes()
            if meta["digest"] == digest and meta["sha256"] == hashlib.sha256(data).hexdigest():
                self.index = faiss.deserialize_index(np.frombuffer(data, dtype=np.uint8))
                self.ids = meta["ids"]
                return

        self.ids = []
        texts = []
        for record in self.records.values():
            for text in documents(record, self.model.tokenizer, self.model.max_seq_length):
                self.ids.append(record.id)
                texts.append(text)
        vectors = self.encode(texts)
        self.index = faiss.IndexFlatIP(vectors.shape[1])
        self.index.add(vectors)
        data = faiss.serialize_index(self.index).tobytes()
        index_path.write_bytes(data)
        meta = {"digest": digest, "model": EMBEDDER, "ids": self.ids,
                "sha256": hashlib.sha256(data).hexdigest()}
        meta_path.write_text(json.dumps(meta), encoding="utf-8")

    def encode(self, texts: list[str]) -> np.ndarray:
        return self.model.encode(texts, normalize_embeddings=True, show_progress_bar=False,
                                 batch_size=32, convert_to_numpy=True)

    def find(self, question: str, k: int = TOP_K) -> list[Hit]:
        if not question.strip() or k <= 0:
            return []
        # Searching every vector is inexpensive here. Rank distinct source rows,
        # so several long chunks from one FAQ cannot crowd out other results.
        scores, indices = self.index.search(self.encode([question]), self.index.ntotal)
        hits = {}
        for score, index in zip(scores[0], indices[0]):
            row_id = self.ids[index]
            if row_id not in hits:
                hits[row_id] = Hit(self.records[row_id], float(score))
            if len(hits) >= k:
                break
        return list(hits.values())


if __name__ == "__main__":
    engine = Search()
    print(f"{len(engine.records)} records, {engine.index.ntotal} vectors, {engine.index.d} dimensions")
    for result in engine.find("Where can I find my timetable?"):
        print(result.record.id, round(result.score, 3), result.record.question)
