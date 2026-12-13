"""Role based access. Every page calls require() before showing anything."""
import streamlit as st

from database.models import User
from database.operations import get

PERMISSIONS = {
    "resident": {"report", "notifications"},
    "engineer": {"report", "notifications", "view", "buildings", "inspect", "analyze",
                 "assess", "maintain", "export", "review_reports"},
    "admin": {"notifications", "view", "buildings", "export", "review_reports", "admin"},
}


def can(user, permission):
    return bool(user) and permission in PERMISSIONS.get(user.role, set())


def current_user():
    """Re-read from the database so deactivation or role changes apply at once."""
    uid = st.session_state.get("user_id")
    user = get(User, uid) if uid else None
    return user if user and user.active else None


def require(permission):
    user = current_user()
    if not can(user, permission):
        st.error("ليست لديك صلاحية لعرض هذه الصفحة.")
        st.stop()
    return user
