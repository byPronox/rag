import logging

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from config.settings import settings
from models.schema import Base

logger = logging.getLogger("core.database")

engine = create_engine(settings.DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    logger.info("Verificando extensión pgvector y creando tablas...")
    with engine.connect() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
        conn.commit()
    Base.metadata.create_all(bind=engine)
    logger.info("Base de datos inicializada con éxito.")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
