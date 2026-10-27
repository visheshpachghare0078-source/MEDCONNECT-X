"""Operator commands for tasks that must not be exposed as public API routes."""

from __future__ import annotations

import argparse
from getpass import getpass
from uuid import uuid4
from urllib.parse import quote

from app.core.security import hash_password
from app.db.session import SessionLocal, init_db
from app.repositories.user_repository import UserRepository
from app.services.admin_mfa_service import AdminMFAService
from app.services.audit_service import AuditService
from app.services.errors import MedicalDocumentStorageError
from app.services.medical_document_service import MedicalDocumentService


def create_admin(email: str, full_name: str | None) -> None:
    """Create an administrator account from a trusted local shell."""
    normalized_email = email.strip().lower()
    if "@" not in normalized_email:
        raise ValueError("Enter a valid email address.")

    password = getpass("Admin password (minimum 12 characters): ")
    if len(password) < 12:
        raise ValueError("Password must be at least 12 characters.")
    confirmation = getpass("Confirm admin password: ")
    if password != confirmation:
        raise ValueError("Passwords do not match.")

    init_db()
    secret = AdminMFAService.generate_secret()
    with SessionLocal() as session:
        repository = UserRepository(session)
        if repository.get_by_email(normalized_email):
            raise ValueError("An account with this email already exists.")
        user = repository.create(
            user_id=str(uuid4()),
            email=normalized_email,
            full_name=full_name or "Administrator",
            role="admin",
            password_hash=hash_password(password),
            mfa_secret_encrypted=AdminMFAService.encrypt_secret(secret),
        )
        AuditService.record(
            session,
            actor_user_id=None,
            action="auth.admin_mfa_provisioned",
            resource_type="user",
            resource_id=user.id,
        )
        session.commit()
    _print_mfa_enrollment(normalized_email, secret)


def rotate_admin_mfa(email: str) -> None:
    """Replace an administrator's TOTP secret after a trusted operator action."""
    normalized_email = email.strip().lower()
    init_db()
    secret = AdminMFAService.generate_secret()
    with SessionLocal() as session:
        user = UserRepository(session).get_by_email(normalized_email)
        if user is None or user.role != "admin":
            raise ValueError("No administrator account exists for this email.")
        user.mfa_secret_encrypted = AdminMFAService.encrypt_secret(secret)
        user.mfa_last_totp_step = None
        user.auth_token_version += 1
        AuditService.record(
            session,
            actor_user_id=None,
            action="auth.admin_mfa_reprovisioned",
            resource_type="user",
            resource_id=user.id,
        )
        session.commit()
    _print_mfa_enrollment(normalized_email, secret)


def reset_admin_password(email: str) -> None:
    """Reset an administrator password from a trusted operator shell."""
    normalized_email = email.strip().lower()
    if "@" not in normalized_email:
        raise ValueError("Enter a valid email address.")

    password = getpass("New admin password (minimum 12 characters): ")
    if len(password) < 12:
        raise ValueError("Password must be at least 12 characters.")
    confirmation = getpass("Confirm new admin password: ")
    if password != confirmation:
        raise ValueError("Passwords do not match.")

    init_db()
    with SessionLocal() as session:
        user = UserRepository(session).get_by_email(normalized_email)
        if user is None or user.role != "admin" or user.deleted_at is not None:
            raise ValueError("No active administrator account exists for this email.")

        user.password_hash = hash_password(password)
        user.auth_token_version += 1
        AuditService.record(
            session,
            actor_user_id=None,
            action="auth.admin_password_reset",
            resource_type="user",
            resource_id=user.id,
        )
        session.commit()

    print("Administrator password updated; existing access tokens are invalidated.")


def _print_mfa_enrollment(email: str, secret: str) -> None:
    """Print a one-time authenticator enrollment URI for the operator."""
    label = quote(f"MEDCONNECT X:{email}", safe="")
    issuer = quote("MEDCONNECT X", safe="")
    print("Administrator MFA provisioned. Add this secret to an authenticator now:")
    print(f"Secret: {secret}")
    print(
        f"URI: otpauth://totp/{label}?secret={secret}&issuer={issuer}"
        "&algorithm=SHA1&digits=6&period=30"
    )
    print("This enrollment secret will not be shown again. Store and share it securely.")


def main() -> None:
    parser = argparse.ArgumentParser(description="MEDCONNECT X operator commands")
    subparsers = parser.add_subparsers(dest="command", required=True)
    admin_parser = subparsers.add_parser("create-admin", help="create an admin from this trusted shell")
    admin_parser.add_argument("--email", required=True)
    admin_parser.add_argument("--name")
    mfa_parser = subparsers.add_parser(
        "rotate-admin-mfa", help="replace an admin authenticator secret from this trusted shell"
    )
    mfa_parser.add_argument("--email", required=True)
    password_parser = subparsers.add_parser(
        "reset-admin-password", help="reset an admin password from this trusted shell"
    )
    password_parser.add_argument("--email", required=True)
    purge_parser = subparsers.add_parser(
        "purge-expired-medical-documents",
        help="remove expired document objects from private storage",
    )
    purge_parser.add_argument("--limit", type=int, default=100)
    args = parser.parse_args()

    if args.command == "create-admin":
        create_admin(args.email, args.name)
        print("Administrator account created.")
    elif args.command == "rotate-admin-mfa":
        rotate_admin_mfa(args.email)
    elif args.command == "reset-admin-password":
        reset_admin_password(args.email)
    elif args.command == "purge-expired-medical-documents":
        try:
            removed = MedicalDocumentService.purge_expired(limit=args.limit)
        except (MedicalDocumentStorageError, ValueError) as exc:
            raise SystemExit(str(exc)) from exc
        print(f"Expired medical documents removed: {removed}")


if __name__ == "__main__":
    main()
