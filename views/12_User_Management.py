import streamlit as st

import config
from authentication import auth
from authentication.permissions import require
from messaging import email_sender
from database.models import AuditLog, Building, Image, Inspection, ResidentReport, User
from database.operations import backup_database, count, fetch, log, update
from computer_vision.model import backend_name
from ui import theme
from ui.components import table, tiles, title

user = require("admin")
title("المستخدمون والنظام", "الحسابات والصلاحيات وسجل النشاط والنسخ الاحتياطية.")
users_tab, add_tab, audit_tab, system_tab = st.tabs(["المستخدمون", "حساب جديد", "سجل النشاط", "حالة النظام"])

with users_tab:
    users = {u.id: u for u in fetch(User, order=User.id)}
    table([{"#": u.id, "المستخدم": u.username, "الاسم": u.full_name, "البريد": u.email or "-", "الدور": config.ROLES[u.role],
            "نشط": "نعم" if u.active else "لا"} for u in users.values()])
    chosen = st.selectbox("تعديل حساب", list(users), format_func=lambda i: users[i].username)
    target = users[chosen]
    with st.form(f"edit{chosen}"):
        role = st.selectbox("الدور", list(config.ROLES), list(config.ROLES).index(target.role),
                            format_func=config.ROLES.get)
        email_in = st.text_input("البريد الإلكتروني (للتنبيهات)", target.email or "")
        active = st.checkbox("الحساب نشط", target.active)
        password = st.text_input("كلمة مرور جديدة (اتركها فارغة للإبقاء)", type="password")
        if st.form_submit_button("حفظ التغييرات", type="primary"):
            problem = auth.password_problem(password) if password else None
            if chosen == user.id and (role != "admin" or not active):
                st.error("لا يمكنك إيقاف حسابك أو إزالة صلاحيتك.")
            elif problem:
                st.error(problem)
            elif email_in.strip() and not email_sender.valid_email(email_in.strip()):
                st.error("البريد الإلكتروني غير صالح.")
            elif role in ("engineer", "admin") and not email_in.strip():
                st.error("المهندس والمسؤول يحتاجان بريدًا إلكترونيًا.")
            elif email_in.strip() and any(o.id != chosen and o.email == email_in.strip().lower() for o in users.values()):
                st.error("هذا البريد مستخدم في حساب آخر.")
            else:
                values = {"role": role, "active": active, "email": email_in.strip().lower() or None}
                if password:
                    values.update(password_hash=auth.hash_password(password),
                                  failed_logins=0, locked_until=None)
                update(User, chosen, **values)
                log(user.id, "تعديل مستخدم", f"{target.username} -> {role}, active={active}")
                st.success("تم الحفظ.")

with add_tab:
    with st.form("add_user", clear_on_submit=True):
        full = st.text_input("الاسم الكامل")
        username = st.text_input("اسم المستخدم")
        email = st.text_input("البريد الإلكتروني (إلزامي للمهندس والمسؤول)")
        password = st.text_input("كلمة المرور", type="password")
        role = st.selectbox("الدور", list(config.ROLES), 1, format_func=config.ROLES.get)
        if st.form_submit_button("إنشاء الحساب", type="primary"):
            created, error = auth.register(username, full, password, role, email)
            if created:
                log(user.id, "إنشاء مستخدم", created.username)
                st.success("تم إنشاء الحساب.")
            else:
                st.error(error)

with audit_tab:
    names = {u.id: u.username for u in fetch(User)}
    table([{"الوقت (UTC)": f"{a.created_at:%Y-%m-%d %H:%M:%S}", "المستخدم": names.get(a.user_id, "-"),
            "الإجراء": a.action, "التفاصيل": a.details}
           for a in fetch(AuditLog, order=AuditLog.id.desc(), limit=300)])

with system_tab:
    tiles([("مبانٍ", count(Building), theme.CYAN), ("فحوص", count(Inspection), theme.GREEN),
           ("صور", count(Image), theme.BLUE), ("بلاغات", count(ResidentReport), theme.AMBER)])
    st.write(f"محرك تحليل الصور: {backend_name()}")
    engineers = [u for u in fetch(User) if u.role == "engineer" and u.active]
    st.write(f"البريد الإلكتروني: {'مفعّل (SMTP)' if email_sender.configured() else 'غير مضبوط: الرسائل تُحفظ في data/outbox ولا تُرسل'}"
             f" — مهندسون بلا بريد: {sum(not u.email for u in engineers)}")
    if user.email and st.button("إرسال رسالة اختبار لبريدي"):
        st.info("النتيجة: " + email_sender.send(user.id, user.email, "BUNYAN AI: رسالة اختبار",
                                                  "هذه رسالة اختبار لتنبيهات BUNYAN AI.", dedupe=False))
    if st.button("إنشاء نسخة احتياطية", type="primary"):
        path = backup_database()
        if path:
            log(user.id, "نسخة احتياطية", path.name)
            st.session_state["backup"] = (path.name, path.read_bytes())
        else:
            st.warning("استخدم أدوات PostgreSQL للنسخ الاحتياطي.")
    if "backup" in st.session_state:
        name, data = st.session_state["backup"]
        st.download_button("تحميل النسخة", data, name)
    st.caption("النسخة تشمل قاعدة البيانات. انسخ مجلد data/images معها. "
               "للتشغيل الفعلي بدون بيانات تجريبية اضبط BUNYAN_NO_DEMO=1 على قاعدة جديدة.")
