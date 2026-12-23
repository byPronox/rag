import logging

from sqlalchemy.orm import Session

from config.settings import settings
from database.connection import SessionLocal
from models.schema import GlobalSetting, Platform, User
from security.jwt_handler import get_password_hash

logger = logging.getLogger("core.seed")


def _ensure_admin(db: Session):
    if db.query(User).filter(User.role == "admin").first():
        return
    if not settings.INITIAL_ADMIN_EMAIL or not settings.INITIAL_ADMIN_PASSWORD:
        logger.warning("No hay administrador: define INITIAL_ADMIN_EMAIL e INITIAL_ADMIN_PASSWORD para crearlo.")
        return
    db.add(User(
        email=settings.INITIAL_ADMIN_EMAIL,
        hashed_password=get_password_hash(settings.INITIAL_ADMIN_PASSWORD),
        role="admin",
        is_active=True,
    ))
    db.commit()
    logger.info("Administrador inicial creado: %s", settings.INITIAL_ADMIN_EMAIL)


def _ensure_platform(db: Session):
    if db.query(Platform).first():
        return
    db.add(Platform(id="odoo", name="Odoo", is_active=True))
    db.commit()
    logger.info("Plataforma inicial registrada: Odoo.")


def _ensure_global_settings(db: Session):
    if db.query(GlobalSetting).first():
        return
    db.add(GlobalSetting(id=1))
    db.commit()
    logger.info("Configuración global inicializada.")


def seed_initial_data():
    db = SessionLocal()
    try:
        _ensure_admin(db)
        _ensure_platform(db)
        _ensure_global_settings(db)
    except Exception:
        logger.exception("Error al crear los datos iniciales")
    finally:
        db.close()
