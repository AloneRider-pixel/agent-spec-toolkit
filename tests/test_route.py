"""Routing-eval internals without downloading the embedding model: BM25 path only."""
from pathlib import Path

from rank_bm25 import BM25Okapi

from agentspec.route_eval import tok
from agentspec.spec import parse_spec

FIX = Path(__file__).parent / "fixtures"


def test_tokenizer():
    assert tok("RAG Pipeline, v2.0!") == ["rag", "pipeline", "v2.0"]


def test_bm25_prefers_rag_spec_for_rag_task():
    # 4-doc corpus: with N=2 every term has negative idf (rank_bm25), which is degenerate.
    rag = parse_spec(FIX / "engineering-rag-pipeline-engineer.md")
    filler = [
        "Sourdough bread recipe with flour water salt and a long slow rise overnight.",
        "A guide to backyard chicken keeping, feed ratios, coop cleaning and fencing.",
        "Notes on municipal parking policy, permit zones and curb access studies.",
    ]
    corpus = [rag.search_text()] + filler
    bm25 = BM25Okapi([tok(c) for c in corpus], epsilon=0.25)
    scores = bm25.get_scores(tok("chunking strategy retrieval recall reranker evals"))
    assert int(scores.argmax()) == 0 and scores[0] > 0
