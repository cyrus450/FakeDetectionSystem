"""Interactive maintenance for the local app database. Run from the project root."""
import argparse
import sys
from getpass import getpass

from sqlalchemy import text

from backend.database.session import engine
from backend.security.hashing import hash_password, verify_password


def reset(database, user_id, email):
    identity = {"id": user_id, "email": email}
    match = "WHERE id = :id AND email = :email"
    with database.connect() as conn:
        if conn.scalar(text("SELECT id FROM users " + match), identity) is None:
            raise SystemExit("ID and email do not match. No changes made.")
    print(f"Resetting the password for {email} (ID {user_id}). Ctrl+C cancels.")
    password = getpass("New password: ")
    if len(password) < 12 or len(password.encode("utf-8")) > 72:
        raise SystemExit("Use at least 12 characters and at most 72 UTF-8 bytes. No changes made.")
    if password != getpass("Repeat new password: "):
        raise SystemExit("Passwords differ. No changes made.")
    digest = hash_password(password)
    with database.begin() as conn:
        saved = conn.scalar(
            text("UPDATE users SET password_hash = :digest " + match + " RETURNING password_hash"),
            {**identity, "digest": digest},
        )
        if not saved or not verify_password(password, saved):
            raise SystemExit("Verification failed. No changes made.")
    print("Password updated and verified.")


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("user_id", type=int)
    args.add_argument("email")
    options = args.parse_args()
    if not sys.stdin.isatty() or engine.url.host not in {"localhost", "127.0.0.1"}:
        raise SystemExit("Use an interactive terminal and the local database.")
    reset(engine, options.user_id, options.email)
