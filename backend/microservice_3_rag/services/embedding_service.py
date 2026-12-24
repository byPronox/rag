import logging

import torch
from sentence_transformers import SentenceTransformer

from config.settings import settings

log = logging.getLogger("rag.embeddings")

torch.set_num_threads(settings.TORCH_NUM_THREADS)


class EmbeddingService:
    def __init__(self):
        log.info("Loading embedding model: %s", settings.EMBEDDING_MODEL)
        self.model = SentenceTransformer(settings.EMBEDDING_MODEL)
        self.model.encode("warmup", show_progress_bar=False)

    def generate_vector(self, text: str) -> list[float]:
        return self.model.encode(text, show_progress_bar=False).tolist()


embedding_service = EmbeddingService()
