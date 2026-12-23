import os


class Settings:
    DATABASE_URL = os.environ["DATABASE_URL"].replace("postgres://", "postgresql://", 1)
    SECRET_KEY = os.environ["SECRET_KEY"]
    FRONTEND_URLS = [url.strip() for url in os.getenv("FRONTEND_URLS", "").split(",") if url.strip()]
    ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))
    INITIAL_ADMIN_EMAIL = os.getenv("INITIAL_ADMIN_EMAIL")
    INITIAL_ADMIN_PASSWORD = os.getenv("INITIAL_ADMIN_PASSWORD")
    GROQ_TIMEOUT_SECONDS = float(os.getenv("GROQ_TIMEOUT_SECONDS", "15"))

    ALGORITHM = "HS256"
    SESSION_COOKIE_NAME = "rag_token"
    SESSION_COOKIE_MAX_AGE = ACCESS_TOKEN_EXPIRE_MINUTES * 60


settings = Settings()
