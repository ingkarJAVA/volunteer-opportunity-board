# Importing every model here registers all tables on Base.metadata.
from app.models.application import Application, ApplicationStatus
from app.models.opportunity import Opportunity
from app.models.user import User, UserRole

__all__ = ["Application", "ApplicationStatus", "Opportunity", "User", "UserRole"]
