"""Password hashing (PBKDF2), registration and login with lockout."""
import hashlib
import hmac
import os
import re
from datetime import timedelta

from sqlalchemy import select

from database.db import session_scope
from database.models import User, now
from database.operations import add, log
from messaging.email_sender import valid_email

ITERATIONS = 600_000
MAX_ATTEMPTS = 5
LOCK_MINUTES = 10


def hash_password(password, salt=None):
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password, stored):
    salt_hex, _ = stored.split("$")
    return hmac.compare_digest(hash_password(password, bytes.fromhex(salt_hex)), stored)


def password_problem(password):
    if len(password) < 8 or not re.search(r"\d", password) or not re.search(r"[A-Za-z؀-ۿ]", password):
        return "كلمة المرور يجب أن تكون 8 خانات على الأقل وتحتوي على حروف وأرقام."
    return None


def register(username, full_name, password, role="resident", email=None):
    """Returns (user, error). Public sign-up always creates residents."""
    username = username.strip().lower()
    if not re.fullmatch(r"[a-z0-9_.]{3,40}", username):
        return None, "اسم المستخدم: من 3 إلى 40 حرفًا إنجليزيًا أو رقمًا."
    if not full_name.strip():
        return None, "اكتب الاسم الكامل."
    problem = password_problem(password)
    if problem:
        return None, problem
    email = (email or "").strip().lower() or None
    if role in ("engineer", "admin") and not email:
        return None, "حسابات المهندسين والمسؤولين تحتاج بريدًا إلكترونيًا لاستلام التنبيهات."
    if email and not valid_email(email):
        return None, "البريد الإلكتروني غير صالح."
    with session_scope() as s:
        if s.scalar(select(User).where(User.username == username)):
            return None, "اسم المستخدم مستخدم بالفعل."
        if email and s.scalar(select(User).where(User.email == email)):
            return None, "هذا البريد مستخدم في حساب آخر."
    user = add(User(username=username, full_name=full_name.strip(), email=email,
                    password_hash=hash_password(password), role=role))
    log(user.id, "register", username)
    return user, None


def login(username, password):
    """Returns (user, error)."""
    generic = "اسم المستخدم أو كلمة المرور غير صحيحة."
    with session_scope() as s:
        ident = username.strip().lower()
        user = s.scalar(select(User).where(User.email == ident if "@" in ident else User.username == ident))
        if not user or not user.active:
            return None, generic
        if user.locked_until and user.locked_until > now():
            return None, "الحساب موقوف مؤقتًا بسبب محاولات متكررة. حاول بعد دقائق."
        if not verify_password(password, user.password_hash):
            user.failed_logins += 1
            if user.failed_logins >= MAX_ATTEMPTS:
                user.locked_until = now() + timedelta(minutes=LOCK_MINUTES)
                user.failed_logins = 0
            return None, generic
        user.failed_logins = 0
        user.locked_until = None
    log(user.id, "login")
    return user, None
