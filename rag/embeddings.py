"""Modèle d'embeddings local (fastembed / ONNX) : texte -> vecteur de 384 nombres.

Tourne sur le CPU, sans clé API ni coût. Le modèle (~220 Mo) est téléchargé une seule fois
puis mis en cache.
"""
import os
from functools import lru_cache

import numpy as np
from fastembed import TextEmbedding

MODELE = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
CACHE = os.getenv("FASTEMBED_CACHE", os.path.join(os.path.dirname(__file__), "..", ".cache", "fastembed"))


@lru_cache(maxsize=1)
def _modele() -> TextEmbedding:
    return TextEmbedding(model_name=MODELE, cache_dir=CACHE)


def vectoriser(textes: list[str]) -> list[np.ndarray]:
    return list(_modele().embed(textes, batch_size=32))
