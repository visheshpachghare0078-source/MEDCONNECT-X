"""Helper endpoint for staging testing verification approval."""
from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from datetime import datetime, timezone

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.doctor_verification import DoctorVerification
from app.models.user import User

router = APIRouter()

@router.post("/staging/approve-doctor/{email}", tags=["staging"])
def staging_approve_doctor(email: str):
    if settings.environment.lower() not in ("staging", "development"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only available in staging")
    
    with SessionLocal() as session:
        user = session.scalar(select(User).where(User.email == email.lower().strip()))
        if not user:
            raise HTTPException(status_code=404, detail=f"User with email {email} not found")
        
        verification = session.scalar(
            select(DoctorVerification)
            .where(DoctorVerification.doctor_id == user.id)
            .order_by(DoctorVerification.created_at.desc())
        )
        if not verification:
            raise HTTPException(status_code=404, detail="No verification request found for this doctor")
        
        now = datetime.now(timezone.utc)
        verification.status = "approved"
        verification.reviewed_at = now
        verification.reviewer_id = user.id
        session.commit()
        return {
            "status": "approved",
            "doctor_id": user.id,
            "email": user.email,
            "specialty": verification.specialty,
            "license_number": verification.license_number,
            "reviewed_at": str(now)
        }
