"""Local embedding and reranking models (fastembed / ONNX, CPU-friendly).

Models load lazily: the first call downloads them (~100 MB total) and caches them.
"""

from functools import lru_cache

import numpy as np

from .config import EMBED_MODEL, MODELS_DIR, QUERY_PREFIX, RERANK_MODEL


@lru_cache(maxsize=1)
def _embedder():
    from fastembed import TextEmbedding
    return TextEmbedding(EMBED_MODEL, cache_dir=str(MODELS_DIR))


@lru_cache(maxsize=1)
def _reranker():
    from fastembed.rerank.cross_encoder import TextCrossEncoder
    return TextCrossEncoder(model_name=RERANK_MODEL, cache_dir=str(MODELS_DIR))


def embed_documents(texts: list[str]) -> list[np.ndarray]:
    return list(_embedder().embed(texts))


def embed_query(text: str) -> np.ndarray:
    # fastembed doesn't add query instructions, so add the one the model was trained with (if any).
    return next(iter(_embedder().query_embed(QUERY_PREFIX + text)))


def rerank_scores(query: str, texts: list[str]) -> list[float]:
    """Higher = more relevant. Raw cross-encoder logits, not probabilities."""
    return [float(s) for s in _reranker().rerank(query, texts)]
