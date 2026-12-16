from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user, require_role
from app.models import Application, Opportunity, User, UserRole
from app.schemas import (ApplicationPublic, OpportunityCreate, OpportunityPublic,
                         OpportunityUpdate)

router = APIRouter(prefix="/opportunities", tags=["opportunities"])


@router.get("", response_model=list[OpportunityPublic])
def list_opportunities(
    category: str | None = None,
    location: str | None = None,
    keyword: str | None = None,
    organizer_id: int | None = Query(default=None, ge=1),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = select(Opportunity).order_by(Opportunity.created_at.desc(), Opportunity.id.desc()).offset(skip).limit(limit)
    if category:
        query = query.where(Opportunity.category.ilike(f"%{category.strip()}%"))
    if location:
        query = query.where(Opportunity.location.ilike(f"%{location.strip()}%"))
    if keyword and keyword.strip():
        pattern = f"%{keyword.strip()}%"
        query = query.where(or_(Opportunity.title.ilike(pattern),
                                Opportunity.description.ilike(pattern),
                                Opportunity.category.ilike(pattern),
                                Opportunity.location.ilike(pattern)))
    if organizer_id is not None:
        query = query.where(Opportunity.organizer_id == organizer_id)
    return db.scalars(query).all()


@router.post("", response_model=OpportunityPublic, status_code=status.HTTP_201_CREATED)
def create_opportunity(
    payload: OpportunityCreate,
    db: Session = Depends(get_db),
    organizer: User = Depends(require_role(UserRole.ORGANIZER)),
):
    opportunity = Opportunity(**payload.model_dump(), organizer_id=organizer.id)
    db.add(opportunity)
    db.commit()
    db.refresh(opportunity)
    return opportunity


@router.get("/{opportunity_id}", response_model=OpportunityPublic)
def get_opportunity(opportunity_id: int, db: Session = Depends(get_db)):
    opportunity = db.get(Opportunity, opportunity_id)
    if opportunity is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Opportunity not found")
    return opportunity


@router.put("/{opportunity_id}", response_model=OpportunityPublic)
def update_opportunity(
    opportunity_id: int,
    payload: OpportunityUpdate,
    db: Session = Depends(get_db),
    organizer: User = Depends(require_role(UserRole.ORGANIZER)),
):
    opportunity = _owned_opportunity(db, opportunity_id, organizer.id)
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Provide at least one field")
    if any(value is None for value in changes.values()):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                            "Opportunity fields cannot be null")
    for field, value in changes.items():
        setattr(opportunity, field, value)
    db.commit()
    db.refresh(opportunity)
    return opportunity


@router.delete("/{opportunity_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_opportunity(
    opportunity_id: int,
    db: Session = Depends(get_db),
    organizer: User = Depends(require_role(UserRole.ORGANIZER)),
):
    opportunity = _owned_opportunity(db, opportunity_id, organizer.id)
    if db.scalar(select(Application.id).where(Application.opportunity_id == opportunity.id).limit(1)):
        raise HTTPException(status.HTTP_409_CONFLICT,
                            "Cannot delete an opportunity that has applications")
    db.delete(opportunity)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT,
                            "Cannot delete an opportunity that has applications") from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{opportunity_id}/applications", response_model=ApplicationPublic,
             status_code=status.HTTP_201_CREATED)
def apply_to_opportunity(
    opportunity_id: int,
    db: Session = Depends(get_db),
    student: User = Depends(require_role(UserRole.STUDENT)),
):
    opportunity = db.scalar(select(Opportunity).where(Opportunity.id == opportunity_id).with_for_update())
    if opportunity is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Opportunity not found")
    if opportunity.organizer_id == student.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You cannot apply to your own opportunity")
    existing = db.scalar(select(Application.id).where(
        Application.student_id == student.id,
        Application.opportunity_id == opportunity.id,
    ).limit(1))
    if existing is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "You have already applied to this opportunity")
    application = Application(student_id=student.id, opportunity_id=opportunity.id)
    db.add(application)
    db.commit()
    db.refresh(application)
    return application


@router.get("/{opportunity_id}/applications", response_model=list[ApplicationPublic])
def list_opportunity_applications(
    opportunity_id: int,
    db: Session = Depends(get_db),
    organizer: User = Depends(require_role(UserRole.ORGANIZER)),
):
    opportunity = _owned_opportunity(db, opportunity_id, organizer.id)
    return db.scalars(select(Application).where(Application.opportunity_id == opportunity.id)
                      .order_by(Application.applied_at)).all()


def _owned_opportunity(db: Session, opportunity_id: int, organizer_id: int) -> Opportunity:
    opportunity = db.get(Opportunity, opportunity_id)
    if opportunity is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Opportunity not found")
    if opportunity.organizer_id != organizer_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This opportunity belongs to another organizer")
    return opportunity
