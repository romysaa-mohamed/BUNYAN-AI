import streamlit as st

from authentication.permissions import require
from database.models import Notification
from database.operations import fetch, update
from ui import theme
from ui.components import card, title

user = require("notifications")
title("الإشعارات")
rows = fetch(Notification, Notification.user_id == user.id, order=Notification.id.desc(), limit=100)
unread = [n for n in rows if not n.is_read]
if unread and st.button("تعليم الكل كمقروء"):
    for n in unread:
        update(Notification, n.id, is_read=True)
    st.rerun()
if not rows:
    st.info("لا توجد إشعارات.")
for n in rows:
    card(n.message, f"{n.created_at:%Y-%m-%d %H:%M} UTC", None if n.is_read else theme.CYAN)
