import logging
import threading

import torch
from sentence_transformers import SentenceTransformer

from config.settings import Config

log = logging.getLogger("sync.embeddings")

torch.set_num_threads(Config.TORCH_NUM_THREADS)


class EmbeddingService:
    def __init__(self):
        log.info("Loading embedding model: %s (torch threads=%s)...", Config.EMBEDDING_MODEL, torch.get_num_threads())
        self.model = SentenceTransformer(Config.EMBEDDING_MODEL)
        self._lock = threading.Lock()
        log.info("Model loaded successfully.")

    def generate_vector(self, text):
        with self._lock:
            return self.model.encode(text, show_progress_bar=False).tolist()


embedding_service = EmbeddingService()
