"""Task->agent routing evaluation: can a retriever pick the right specialist from its spec?

Modes: bm25 (rank-bm25) and dense (local embeddings via fastembed, CPU, no API key).
Metrics: hit@1 / hit@3 / hit@5 / MRR against a labeled task set (eval/routing_tasks.json).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
from rank_bm25 import BM25Okapi

from .spec import AgentSpec

EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


def tok(s: str) -> list[str]:
    return re.findall(r"[a-z0-9$%.]+", s.lower())


def evaluate_routing(specs: list[AgentSpec], tasks: list[dict], k: int = 5) -> dict:
    """tasks: [{"task": str, "expect": "<division>/<file>.md"}]"""
    usable = [s for s in specs if s.name and s.description]
    corpus = [s.search_text() for s in usable]
    by_rel = {f"{s.division}/{s.path.name}": i for i, s in enumerate(usable)}

    bm25 = BM25Okapi([tok(c) for c in corpus], epsilon=0.25)  # floor negative idf (rank_bm25 pitfall on rare terms)
    from fastembed import TextEmbedding
    model = TextEmbedding(model_name=EMBEDDING_MODEL)
    parts = []
    for i in range(0, len(corpus), 16):  # small batches: low-RAM machines
        parts.extend(model.embed(corpus[i : i + 16]))
    doc = np.array(parts)
    doc = doc / np.linalg.norm(doc, axis=1, keepdims=True)

    rows, ranks = [], {"bm25": [], "dense": []}
    for t in tasks:
        gi = by_rel.get(t["expect"])
        scores = {}
        scores["bm25"] = bm25.get_scores(tok(t["task"]))
        qe = np.array(list(model.embed([QUERY_PREFIX + t["task"]])))[0]
        scores["dense"] = doc @ (qe / np.linalg.norm(qe))
        row = {"task": t["task"], "expect": t["expect"]}
        for name, sc in scores.items():
            order = np.argsort(-np.asarray(sc))[:k]
            rank = next((i + 1 for i, idx in enumerate(order) if idx == gi), None) if gi is not None else None
            ranks[name].append(rank)
            row[f"{name}_rank"] = rank
            row[f"{name}_top"] = f"{usable[order[0]].division}/{usable[order[0]].path.name}"
        rows.append(row)

    def stats(rs):
        n = len(rs)
        return {
            "hit_at_1": round(sum(1 for r in rs if r == 1) / n, 4),
            "hit_at_3": round(sum(1 for r in rs if r and r <= 3) / n, 4),
            "hit_at_5": round(sum(1 for r in rs if r) / n, 4),
            "mrr": round(sum(1 / r for r in rs if r) / n, 4),
        }

    return {
        "summary": {
            "tasks": len(rows), "agents": len(usable), "embedding_model": EMBEDDING_MODEL,
            "bm25": stats(ranks["bm25"]), "dense": stats(ranks["dense"]),
        },
        "rows": rows,
    }


def load_tasks(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))["tasks"]
