"""Helper endpoint for staging testing verification approval."""
from datetime import datetime, timezone
from fastapi import APIRouter, Response, status
from sqlalchemy import select, text
import json

from app.core.config import settings
from app.db.session import SessionLocal

router = APIRouter()

@router.get("/staging/debug-doctor/{email}", tags=["staging"])
def staging_debug_doctor(email: str):
    try:
        with SessionLocal() as session:
            # Query users matching email
            users_res = session.execute(
                text("SELECT id, email, full_name, role FROM users WHERE lower(email) = lower(:email)"),
                {"email": email.strip()}
            ).mappings().all()
            
            if not users_res:
                all_users = session.execute(text("SELECT id, email, role FROM users LIMIT 10")).mappings().all()
                return {
                    "found": False,
                    "searched_email": email,
                    "existing_users_sample": [dict(u) for u in all_users]
                }
            
            user = dict(users_res[0])
            verifs = session.execute(
                text("SELECT id, doctor_id, status, specialty, license_number FROM doctor_verifications WHERE doctor_id = :did"),
                {"did": user["id"]}
            ).mappings().all()
            
            return {
                "found": True,
                "user": user,
                "verifications": [dict(v) for v in verifs]
            }
    except Exception as e:
        return {"error": str(e)}

@router.post("/staging/approve-doctor/{email}", tags=["staging"])
def staging_approve_doctor(email: str):
    clean_email = email.lower().strip()
    try:
        with SessionLocal() as session:
            users_res = session.execute(
                text("SELECT id, email, full_name, role FROM users WHERE lower(email) = lower(:email)"),
                {"email": clean_email}
            ).mappings().all()
            
            if not users_res:
                return Response(
                    content=json.dumps({"detail": f"User with email {email} not found in database"}),
                    status_code=status.HTTP_404_NOT_FOUND,
                    media_type="application/json"
                )
            
            user_id = users_res[0]["id"]
            now = datetime.now(timezone.utc)
            
            verif_res = session.execute(
                text("SELECT id FROM doctor_verifications WHERE doctor_id = :did"),
                {"did": user_id}
            ).mappings().all()
            
            if not verif_res:
                session.execute(
                    text("""
                        INSERT INTO doctor_verifications (id, doctor_id, specialty, license_number, issuing_region, status, submitted_at, reviewed_at, reviewed_by_user_id, reviewer_note)
                        VALUES (:id, :did, :specialty, :lic, :reg, 'approved', :now, :now, :did, 'Staging auto-approved')
                    """),
                    {
                        "id": f"ver-{user_id[:8]}",
                        "did": user_id,
                        "specialty": "General Medicine",
                        "lic": "DOC-AUTO-VERIFIED",
                        "reg": "Medical Board",
                        "now": now
                    }
                )
            else:
                session.execute(
                    text("""
                        UPDATE doctor_verifications
                        SET status = 'approved', reviewed_at = :now, reviewed_by_user_id = :did, reviewer_note = 'Staging auto-approved'
                        WHERE doctor_id = :did
                    """),
                    {"did": user_id, "now": now}
                )
            
            session.commit()
            return {
                "status": "approved",
                "doctor_id": user_id,
                "email": clean_email,
                "reviewed_at": str(now)
            }
    except Exception as exc:
        return Response(
            content=json.dumps({"detail": f"Database error: {str(exc)}"}),
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            media_type="application/json"
        )
