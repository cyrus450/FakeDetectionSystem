"""Issue an offline code from the authorized local database terminal."""
import sys

from backend.database.init_db import engine
from backend.database.session import SessionLocal
from backend.services.password_reset import issue_code


def main():
    if not (sys.stdin.isatty() and sys.stdout.isatty()) or engine.url.host not in {"localhost", "127.0.0.1"}:
        raise SystemExit("Use an interactive terminal and the local database.")
    email = input("Exact account email: ").strip()
    with SessionLocal.begin() as db:
        code = issue_code(db, email)
    if not code:
        raise SystemExit("Check the exact email and wait one minute between requests.")
    print("Private reset code (single use, 15 minutes):", code)


if __name__ == "__main__":
    main()
