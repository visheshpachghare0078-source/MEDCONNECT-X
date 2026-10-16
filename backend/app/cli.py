"""Operator commands for tasks that must not be exposed as public API routes."""

from __future__ import annotations

import argparse
from getpass import getpass
from uuid import uuid4

from app.core.security import hash_password
from app.db.session import SessionLocal, init_db
from app.repositories.user_repository import UserRepository


def create_admin(email: str, full_name: str | None) -> None:
    """Create an administrator account from a trusted local shell."""
    normalized_email = email.strip().lower()
    if "@" not in normalized_email:
        raise ValueError("Enter a valid email address.")

    password = getpass("Admin password (minimum 8 characters): ")
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters.")
    confirmation = getpass("Confirm admin password: ")
    if password != confirmation:
        raise ValueError("Passwords do not match.")

    init_db()
    with SessionLocal() as session:
        repository = UserRepository(session)
        if repository.get_by_email(normalized_email):
            raise ValueError("An account with this email already exists.")
        repository.create(
            user_id=str(uuid4()),
            email=normalized_email,
            full_name=full_name or "Administrator",
            role="admin",
            password_hash=hash_password(password),
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="MEDCONNECT X operator commands")
    subparsers = parser.add_subparsers(dest="command", required=True)
    admin_parser = subparsers.add_parser("create-admin", help="create an admin from this trusted shell")
    admin_parser.add_argument("--email", required=True)
    admin_parser.add_argument("--name")
    args = parser.parse_args()

    if args.command == "create-admin":
        create_admin(args.email, args.name)
        print("Administrator account created.")


if __name__ == "__main__":
    main()
