from authentication import auth
from authentication.permissions import can
from database.models import Base, Building, User
from database.operations import backup_database, count, fetch


def test_eighteen_tables_and_seed():
    assert len(Base.metadata.tables) == 18
    assert count(Building) >= 5


def test_passwords_are_hashed_and_login_locks():
    user, error = auth.register("tester_1", "Test User", "abc12345")
    assert error is None and user.role == "resident" and "abc12345" not in user.password_hash
    assert auth.login("tester_1", "abc12345")[0]
    for _ in range(auth.MAX_ATTEMPTS):
        assert auth.login("tester_1", "wrong-pass1")[0] is None
    assert auth.login("tester_1", "abc12345")[0] is None  # locked


def test_weak_password_and_duplicate_rejected():
    assert auth.register("tester_2", "T", "short")[0] is None
    assert auth.register("engineer", "T", "abc12345")[0] is None


def test_role_permissions():
    roles = {u.role: u for u in fetch(User)}
    assert not can(roles["resident"], "view")
    assert not can(roles["resident"], "assess")
    assert can(roles["engineer"], "assess")
    assert not can(roles["admin"], "assess")  # only the inspecting engineer approves
    assert can(roles["admin"], "admin") and not can(roles["engineer"], "admin")


def test_backup():
    assert backup_database().stat().st_size > 0
