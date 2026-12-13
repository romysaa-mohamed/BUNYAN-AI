"""Command line helper:  python manage.py create-admin <username>"""
import getpass
import sys

from authentication.auth import register
from database.db import init_db


def main():
    if len(sys.argv) != 3 or sys.argv[1] != "create-admin":
        raise SystemExit(__doc__)
    init_db()
    email = input("Email (for alerts): ").strip()
    password = getpass.getpass("Password: ")
    user, error = register(sys.argv[2], "System Administrator", password, role="admin", email=email)
    print(error or f"Admin '{user.username}' created.")


if __name__ == "__main__":
    main()
