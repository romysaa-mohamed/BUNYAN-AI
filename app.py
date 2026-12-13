"""BUNYAN AI entry point:  streamlit run app.py"""
import streamlit as st

import config
from authentication import auth
from authentication.permissions import can, current_user
from database.db import init_db
from database.models import Notification, User
from database.operations import count, log
from database.seed import seed
from ui import theme
from ui.components import html, tower_svg

st.set_page_config(page_title="BUNYAN AI", page_icon="🏗️", layout="wide")


@st.cache_resource(show_spinner="جارٍ تجهيز قاعدة البيانات...")
def bootstrap():
    init_db()
    if config.SEED_DEMO:
        seed()


bootstrap()
theme.inject()


def welcome():
    left, right = st.columns([1.1, 1], gap="large", vertical_alignment="center")
    with left:
        html('<div class="hero"><h1>BUNYAN AI</h1><h2>ذكاء المباني من أجل مستقبل أكثر أمانًا</h2>'
             '<p>سجل رقمي لكل مبنى يجمع الصور وقياسات الفحص وبلاغات السكان والطقس والزلازل، '
             'ويرتب أولويات المعاينة الهندسية مع توضيح السبب.</p></div>')
        login_tab, signup_tab = st.tabs(["تسجيل الدخول", "إنشاء حساب"])
        with login_tab:
            with st.form("login"):
                username = st.text_input("اسم المستخدم أو البريد الإلكتروني")
                password = st.text_input("كلمة المرور", type="password")
                if st.form_submit_button("دخول", type="primary", width="stretch"):
                    user, error = auth.login(username, password)
                    if user:
                        st.session_state.clear()
                        st.session_state["user_id"] = user.id
                        st.rerun()
                    st.error(error)
            if count(User, User.username == "engineer") and config.SEED_DEMO:
                st.caption("وضع العرض التجريبي مفعّل. بيانات الدخول في ملف data/demo_credentials.txt "
                           "على الخادم، وتُعطَّل بتشغيل BUNYAN_NO_DEMO=1.")
        with signup_tab:
            with st.form("signup", clear_on_submit=False):
                full = st.text_input("الاسم الكامل")
                username = st.text_input("اسم المستخدم (بالإنجليزية)")
                password = st.text_input("كلمة المرور", type="password",
                                         help="8 خانات على الأقل، حروف وأرقام")
                if st.form_submit_button("إنشاء حساب ساكن", width="stretch"):
                    user, error = auth.register(username, full, password)
                    if user:
                        st.success("تم إنشاء الحساب. سجّل الدخول من التبويب المجاور.")
                    else:
                        st.error(error)
            st.caption("حسابات المهندسين ينشئها مسؤول النظام.")
    with right:
        html(tower_svg(10, {2: (theme.AMBER, 2), 6: (theme.RED, 1)}, scan=True, height=560))
    st.caption(config.DISCLAIMER)


user = current_user()
if not user:
    # Register every page address, so a refresh (new session) shows the login, not "Page not found".
    others = [st.Page(welcome, title="BUNYAN AI", url_path=f.stem.split("_", 1)[1])
              for f in sorted((config.BASE_DIR / "views").glob("*.py"))]
    st.navigation([st.Page(welcome, title="BUNYAN AI", default=True), *others], position="hidden").run()
    st.stop()

unread = count(Notification, Notification.user_id == user.id, ~Notification.is_read)


def page(file, label, icon, **kw):
    return st.Page(f"views/{file}.py", title=label, icon=f":material/{icon}:", **kw)


notifications = page("15_Notifications", f"الإشعارات ({unread})" if unread else "الإشعارات",
                     "notifications")
if can(user, "view"):
    nav = {
        "المتابعة": [page("1_Dashboard", "لوحة التحكم", "space_dashboard", default=True),
                     page("10_Map_Analytics", "الخريطة والتحليلات", "map"), notifications],
        "المباني والأدلة": [page("2_Building_Management", "إدارة المباني", "apartment"),
                            page("9_Building_History", "السجل الرقمي", "history"),
                            page("13_Resident_Reports", "بلاغات السكان", "campaign"),
                            page("14_Maintenance", "الصيانة", "construction")],
        "الفحص": [page("3_Inspection_Management", "إدارة الفحوص", "fact_check"),
                  page("4_Image_Analysis", "تحليل الصور", "center_focus_strong"),
                  page("5_Device_Inspection", "أجهزة الفحص", "sensors"),
                  page("17_Sensor_Analysis", "شذوذ الاهتزاز", "vibration")],
        "البيئة": [page("6_Weather_Monitoring", "الطقس", "partly_cloudy_day"),
                   page("7_Earthquake_Monitoring", "الزلازل", "earthquake")],
        "القرار": [page("8_AI_Analysis", "تحليل الأدلة", "psychology"),
                   page("16_Digital_Twin", "التوأم الرقمي", "deployed_code"),
                   page("11_Reports", "التقارير", "picture_as_pdf"),
                   page("18_Model_Status", "حالة النماذج وحدودها", "rule")],
    }
    if can(user, "admin"):
        nav["الإدارة"] = [page("12_User_Management", "المستخدمون والنظام", "admin_panel_settings")]
else:
    nav = [page("13_Resident_Reports", "بلاغاتي", "campaign", default=True), notifications]

st.logo("assets/logo.svg", size="large")
current = st.navigation(nav, expanded=True)
with st.sidebar:
    st.caption(f"{user.full_name} ({config.ROLES[user.role]})")
    if st.button("تسجيل الخروج", width="stretch"):
        log(user.id, "logout")
        st.session_state.clear()
        st.rerun()
current.run()
