from sqlalchemy import func
from sqlalchemy.orm import Session

from models.schema import AIModel, Platform, User, UserCompany, UserConfig
from security.jwt_handler import generate_api_key, get_password_hash


def find_user_by_email(db: Session, email: str) -> User | None:
    return db.query(User).filter(func.lower(User.email) == email.strip().lower()).first()


def find_user_config(db: Session, user_id: int) -> UserConfig | None:
    return db.query(UserConfig).filter(UserConfig.user_id == user_id).first()


def find_platform(db: Session, platform_id: str) -> Platform | None:
    return db.query(Platform).filter(Platform.id == platform_id).first()


def is_llm_available(db: Session, model_id: str) -> bool:
    return db.query(AIModel.id).filter(
        AIModel.id == model_id, AIModel.type == "llm", AIModel.is_active.is_(True)).first() is not None


def create_account(db: Session, email: str, password: str, role: str, platform: str) -> User:
    user = User(email=email, hashed_password=get_password_hash(password), role=role)
    db.add(user)
    db.flush()
    db.add(UserConfig(user_id=user.id, system_api_key=generate_api_key(), platform=platform))
    db.commit()
    return user


def change_password(db: Session, user: User, new_password: str):
    user.hashed_password = get_password_hash(new_password)
    user.token_version += 1
    db.commit()


def set_account_active(db: Session, user: User, is_active: bool):
    user.is_active = is_active
    user.token_version += 1
    db.query(UserConfig).filter(UserConfig.user_id == user.id).update({"is_active": is_active})
    db.query(UserCompany).filter(UserCompany.user_id == user.id).update({"is_active": is_active})
    db.commit()


def rotate_api_key(db: Session, config: UserConfig) -> str:
    new_key = generate_api_key()
    config.system_api_key = new_key
    db.commit()
    return new_key
