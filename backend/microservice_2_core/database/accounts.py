from sqlalchemy.orm import Session

from models.schema import User, UserConfig
from security.jwt_handler import generate_api_key, get_password_hash


def find_user_by_email(db: Session, email: str) -> User | None:
    return db.query(User).filter(User.email == email).first()


def find_user_config(db: Session, user_id: int) -> UserConfig | None:
    return db.query(UserConfig).filter(UserConfig.user_id == user_id).first()


def create_account(db: Session, email: str, password: str, role: str = "user") -> User:
    user = User(email=email, hashed_password=get_password_hash(password), role=role)
    db.add(user)
    db.flush()
    db.add(UserConfig(user_id=user.id, system_api_key=generate_api_key()))
    db.commit()
    return user


def rotate_api_key(db: Session, config: UserConfig) -> str:
    new_key = generate_api_key()
    config.system_api_key = new_key
    db.commit()
    return new_key
