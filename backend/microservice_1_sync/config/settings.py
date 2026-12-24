import os


def _int(name, default):
    return int(os.getenv(name, default))


def _float(name, default):
    return float(os.getenv(name, default))


def _bool(name, default):
    return os.getenv(name, default).lower() == "true"


def _database_url():
    url = os.getenv("DATABASE_URL")
    return url.replace("postgres://", "postgresql://", 1) if url else None


class Config:
    DATABASE_URL = _database_url()
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

    RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://localhost:5672")
    QUEUE_NAME = os.getenv("RABBITMQ_QUEUE") or "rag_products_queue"
    RETRY_QUEUE_NAME = os.getenv("RABBITMQ_RETRY_QUEUE") or f"{QUEUE_NAME}.retry"
    PARKING_QUEUE_NAME = os.getenv("RABBITMQ_PARKING_QUEUE") or f"{QUEUE_NAME}.parking"
    PREFETCH_COUNT = _int("RABBITMQ_PREFETCH", "1")
    RETRY_DELAY_MS = _int("RABBITMQ_RETRY_DELAY_MS", "15000")
    MAX_RETRIES = _int("SYNC_MAX_RETRIES", "3")
    INFRA_MAX_RETRIES = _int("SYNC_INFRA_MAX_RETRIES", "40")
    RECONCILE_GRACE_MINUTES = _int("RECONCILE_GRACE_MINUTES", "10")

    EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "paraphrase-multilingual-MiniLM-L12-v2")
    EMBED_TEXT_VERSION = os.getenv("EMBED_TEXT_VERSION", "v4")
    EMBED_DESCRIPTION_CHARS = _int("EMBED_DESCRIPTION_CHARS", "350")
    TORCH_NUM_THREADS = _int("TORCH_NUM_THREADS", "1")

    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
    KEYWORDS_ENABLED = _bool("KEYWORDS_ENABLED", "true")
    KEYWORDS_LLM_MODEL = os.getenv("KEYWORDS_LLM_MODEL", "openai/gpt-oss-120b")
    KEYWORDS_BATCH_SIZE = _int("KEYWORDS_BATCH_SIZE", "8")
    KEYWORDS_BATCHES_PER_CYCLE = _int("KEYWORDS_BATCHES_PER_CYCLE", "1")
    KEYWORDS_INTERVAL_SECONDS = _int("KEYWORDS_INTERVAL_SECONDS", "30")
    KEYWORDS_MAX_ATTEMPTS = _int("KEYWORDS_MAX_ATTEMPTS", "3")
    KEYWORDS_MAX_PER_PRODUCT = _int("KEYWORDS_MAX_PER_PRODUCT", "15")
    KEYWORDS_TIMEOUT_SECONDS = _float("KEYWORDS_TIMEOUT_SECONDS", "60")

    ALLOW_PRIVATE_WEBHOOKS = _bool("ALLOW_PRIVATE_WEBHOOKS", "false")
    FEEDBACK_DEDUPE_SECONDS = _int("FEEDBACK_DEDUPE_SECONDS", "600")
    WEBHOOK_TIMEOUT_SECONDS = _float("WEBHOOK_TIMEOUT_SECONDS", "3")
    WEBHOOK_BREAKER_THRESHOLD = _int("WEBHOOK_BREAKER_THRESHOLD", "5")
    WEBHOOK_BREAKER_SECONDS = _int("WEBHOOK_BREAKER_SECONDS", "60")
