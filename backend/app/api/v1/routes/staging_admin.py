"""Helper endpoint for staging testing verification approval."""
import traceback
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.doctor_verification import DoctorVerification
from app.models.user import User

router = APIRouter()

@router.post("/staging/approve-doctor/{email}", tags=["staging"])
def staging_approve_doctor(email: str):
    if settings.environment.lower() not in ("staging", "development"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only available in staging")
    
    try:
        with SessionLocal() as session:
            user = session.scalar(select(User).where(User.email == email.lower().strip()))
            if not user:
                raise HTTPException(status_code=404, detail=f"User with email {email} not found")
            
            verification = session.scalar(
                select(DoctorVerification)
                .where(DoctorVerification.doctor_id == user.id)
                .order_by(DoctorVerification.submitted_at.desc())
            )
            if not verification:
                # If doctor hasn't submitted verification, create and approve it automatically!
                verification = DoctorVerification(
                    id=f"ver-{user.id}",
                    doctor_id=user.id,
                    specialty="General Medicine",
                    license_number="DOC-AUTO-VERIFIED",
                    issuing_region="National Medical Council",
                    status="approved",
                    submitted_at=datetime.now(timezone.utc),
                    reviewed_at=datetime.now(timezone.utc),
                    reviewed_by_user_id=user.id,
                    reviewer_note="Auto-approved for staging testing"
                )
                session.add(verification)
            else:
                now = datetime.now(timezone.utc)
                verification.status = "approved"
                verification.reviewed_at = now
                verification.reviewed_by_user_id = user.id
                verification.reviewer_note = "Auto-approved for staging testing"
            
            session.commit()
            return {
                "status": "approved",
                "doctor_id": user.id,
                "email": user.email,
                "specialty": verification.specialty,
                "license_number": verification.license_number,
                "reviewed_at": str(verification.reviewed_at)
            }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Error: {str(exc)}\n{traceback.format_exc()}")
