from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.application import Application
    from app.models.opportunity import Opportunity


class UserRole(StrEnum):
    STUDENT = "student"
    ORGANIZER = "organizer"


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('student', 'organizer')", name="role"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50))
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # passive_deletes="all": the ORM never nulls child keys; PostgreSQL blocks the delete.
    opportunities: Mapped[list["Opportunity"]] = relationship(
        back_populates="organizer", passive_deletes="all"
    )
    applications: Mapped[list["Application"]] = relationship(
        back_populates="student", passive_deletes="all"
    )
