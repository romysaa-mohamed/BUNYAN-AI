"""Render every page as each role and fail on any exception."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import config

from database.models import User
from database.operations import fetch

ROOT = Path(__file__).resolve().parents[1]
PAGES = sorted(p.name for p in (ROOT / "views").glob("*.py"))
ALLOWED = {"engineer": {p for p in PAGES if p != "12_User_Management.py"},
           "admin": set(PAGES), "resident": {"13_Resident_Reports.py", "15_Notifications.py"}}


@pytest.mark.parametrize("role", list(ALLOWED))
@pytest.mark.parametrize("page", PAGES)
def test_page(role, page):
    app = AppTest.from_file(str(ROOT / "views" / page), default_timeout=40)
    app.session_state["user_id"] = next(u.id for u in fetch(User) if u.username == role)
    app.run()
    assert not app.exception, [e.value for e in app.exception]
    denied = any("صلاحية" in e.value for e in app.error)
    assert denied == (page not in ALLOWED[role])


def test_login_flow():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    app.text_input[0].input("engineer")
    creds = dict(line.split(": ", 1) for line in (config.DATA_DIR / "demo_credentials.txt").read_text().split("\n") if line)
    app.text_input[1].input(creds["engineer"])
    app.button[0].click().run()
    assert not app.exception and app.session_state["user_id"]
