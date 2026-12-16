from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_role
from app.models import Application, ApplicationStatus, Opportunity, User, UserRole
from app.schemas import ApplicationDecision, ApplicationPublic

router = APIRouter(prefix="/applications", tags=["applications"])


@router.get("/me", response_model=list[ApplicationPublic])
def my_applications(
    db: Session = Depends(get_db),
    student: User = Depends(require_role(UserRole.STUDENT)),
):
    return db.scalars(select(Application).where(Application.student_id == student.id)
                      .order_by(Application.applied_at.desc())).all()


@router.patch("/{application_id}/decision", response_model=ApplicationPublic)
def decide_application(
    application_id: int,
    payload: ApplicationDecision,
    db: Session = Depends(get_db),
    organizer: User = Depends(require_role(UserRole.ORGANIZER)),
):
    application = db.scalar(select(Application).where(Application.id == application_id).with_for_update())
    if application is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found")
    opportunity = db.get(Opportunity, application.opportunity_id)
    if opportunity.organizer_id != organizer.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            "Only the opportunity's organizer may decide this application")
    if application.student_id == organizer.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You cannot decide your own application")

    target = payload.status
    current = application.status
    allowed = {
        ApplicationStatus.PENDING: {ApplicationStatus.APPROVED, ApplicationStatus.REJECTED},
        ApplicationStatus.APPROVED: {ApplicationStatus.COMPLETED},
        ApplicationStatus.REJECTED: set(),
        ApplicationStatus.COMPLETED: set(),
    }
    if target not in allowed[current]:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            f"Cannot change application status from {current} to {target}")
    application.status = target
    application.completed_at = datetime.now(timezone.utc) if target == ApplicationStatus.COMPLETED else None
    db.commit()
    db.refresh(application)
    return application
