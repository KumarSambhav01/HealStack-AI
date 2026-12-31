from typing import Optional

from sqlalchemy.orm import Session

from backend.app.models.app_setting import AppSetting

AUTOMATIC_HEALING = "automatic_healing"


def get_setting(db: Session, key: str) -> Optional[str]:
    return (
        db.query(AppSetting.value)
        .filter(AppSetting.key == key)
        .scalar()
    )


def put_setting(db: Session, key: str, value: str):
    """The caller commits."""
    db.merge(AppSetting(key=key, value=value))


def is_automatic_healing_on(db: Session) -> bool:
    """Off until someone turns it on."""
    return get_setting(db, AUTOMATIC_HEALING) == "on"


def set_automatic_healing(db: Session, on: bool):
    put_setting(db, AUTOMATIC_HEALING, "on" if on else "off")
    db.commit()

    print(f"[HEALING] Automatic healing is {'on' if on else 'off'}")
