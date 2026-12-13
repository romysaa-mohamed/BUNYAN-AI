"""Shared data operations. Pages call these instead of repeating queries."""
import sqlite3
import uuid

from sqlalchemy import func, select

import config
from database.db import engine, session_scope
from database.models import AuditLog, Notification, User, now


def fetch(model, *where, order=None, limit=None):
    stmt = select(model).where(*where)
    if order is not None:
        stmt = stmt.order_by(order)
    if limit:
        stmt = stmt.limit(limit)
    with session_scope() as s:
        return list(s.scalars(stmt))


def get(model, pk):
    with session_scope() as s:
        return s.get(model, pk) if pk is not None else None


def count(model, *where):
    with session_scope() as s:
        return s.scalar(select(func.count()).select_from(model).where(*where))


def add(obj):
    with session_scope() as s:
        s.add(obj)
    return obj


def update(model, pk, **values):
    with session_scope() as s:
        obj = s.get(model, pk)
        for key, value in values.items():
            setattr(obj, key, value)
    return obj


def log(user_id, action, details=""):
    add(AuditLog(user_id=user_id, action=action, details=details[:300]))


def notify(message, user_id=None, roles=("engineer", "admin"), email=True):
    """Notify one user, or every active user holding one of the roles. Also emails whoever has an address
    (best effort: a mail problem never breaks the caller)."""
    with session_scope() as s:
        ids = [user_id] if user_id else s.scalars(
            select(User.id).where(User.role.in_(roles), User.active)).all()
        s.add_all([Notification(user_id=i, message=message[:300]) for i in ids])
        targets = [(u.id, u.email) for u in s.scalars(select(User).where(User.id.in_(ids)))
                   if u.email and u.active] if email else []
    for uid, address in targets:
        try:
            from messaging.email_sender import send
            send(uid, address, "BUNYAN AI: تنبيه معاينة", message)
        except Exception:
            pass


def image_file(name):
    """Absolute path of a stored image name (None-safe)."""
    return str(config.IMAGES_DIR / name) if name else None


def new_image_name(suffix=".jpg"):
    return f"{uuid.uuid4().hex}{suffix}"


def backup_database():
    """Consistent copy of the SQLite database (not available for PostgreSQL)."""
    if engine.dialect.name != "sqlite":
        return None
    config.BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    target = config.BACKUP_DIR / f"bunyan_{now():%Y%m%d_%H%M%S}.db"
    source = sqlite3.connect(engine.url.database)
    dest = sqlite3.connect(target)
    with dest:
        source.backup(dest)
    source.close()
    dest.close()
    return target
