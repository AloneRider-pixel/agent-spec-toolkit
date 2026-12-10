"""Task->agent routing evaluation: can a retriever pick the right specialist from its spec?

Modes: bm25 (rank-bm25) and dense (local embeddings via fastembed, CPU, no API key).
Metrics: hit@1 / hit@3 / hit@5 / MRR against a labeled task set (eval/routing_tasks.json).

Both retrievers are optional so `agentspec lint` installs with no dependencies:
the imports happen inside evaluate_routing, and a missing extra is reported with
the exact pip command that fixes it.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .spec import AgentSpec

EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

MODES = ("both", "bm25", "dense")


def tok(s: str) -> list[str]:
    return re.findall(r"[a-z0-9$%.]+", s.lower())


def _bm25_module():
    try:
        from rank_bm25 import BM25Okapi
    except ImportError:  # pragma: no cover - exercised by hand, not in CI
        raise ImportError("route-eval needs the route extra: pip install 'agent-spec-toolkit[route]'") from None
    return BM25Okapi


def _embedder():
    try:
        from fastembed import TextEmbedding
    except ImportError:
        raise ImportError("dense retrieval needs the dense extra: pip install 'agent-spec-toolkit[dense]'") from None
    return TextEmbedding


def evaluate_routing(specs: list[AgentSpec], tasks: list[dict], mode: str = "both") -> dict:
    """tasks: [{"task": str, "expect": "<division>/<file>.md"}]

    mode: "both" (default), "bm25" (no model download), or "dense".
    """
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    import numpy as np

    usable = [s for s in specs if s.name and s.description]
    corpus = [s.search_text() for s in usable]
    by_rel = {s.rel_id: i for i, s in enumerate(usable)}

    scores_for = {}
    if mode in ("both", "bm25"):
        BM25Okapi = _bm25_module()
        bm25 = BM25Okapi([tok(c) for c in corpus], epsilon=0.25)  # floor negative idf (rank_bm25 pitfall on rare terms)
        scores_for["bm25"] = lambda task: bm25.get_scores(tok(task))

    if mode in ("both", "dense"):
        TextEmbedding = _embedder()
        model = TextEmbedding(model_name=EMBEDDING_MODEL)
        parts = []
        for i in range(0, len(corpus), 16):  # small batches: low-RAM machines
            parts.extend(model.embed(corpus[i : i + 16]))
        doc = np.array(parts)
        doc = doc / np.linalg.norm(doc, axis=1, keepdims=True)

        def dense_scores(task: str):
            qe = np.array(list(model.embed([QUERY_PREFIX + task])))[0]
            return doc @ (qe / np.linalg.norm(qe))

        scores_for["dense"] = dense_scores

    rows, ranks = [], {name: [] for name in scores_for}
    k = 5
    for t in tasks:
        gi = by_rel.get(t["expect"])
        row = {"task": t["task"], "expect": t["expect"]}
        for name, score_fn in scores_for.items():
            sc = score_fn(t["task"])
            order = np.argsort(-np.asarray(sc))[:k]
            rank = next((i + 1 for i, idx in enumerate(order) if idx == gi), None) if gi is not None else None
            ranks[name].append(rank)
            row[f"{name}_rank"] = rank
            row[f"{name}_top"] = usable[order[0]].rel_id
        rows.append(row)

    def stats(rs):
        n = len(rs)
        return {
            "hit_at_1": round(sum(1 for r in rs if r == 1) / n, 4),
            "hit_at_3": round(sum(1 for r in rs if r and r <= 3) / n, 4),
            "hit_at_5": round(sum(1 for r in rs if r) / n, 4),
            "mrr": round(sum(1 / r for r in rs if r) / n, 4),
        }

    summary = {"tasks": len(rows), "agents": len(usable), "modes": list(scores_for)}
    if "dense" in scores_for:
        summary["embedding_model"] = EMBEDDING_MODEL
    for name in scores_for:
        summary[name] = stats(ranks[name])
    return {"summary": summary, "rows": rows}


def load_tasks(path: Path) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8"))["tasks"]
