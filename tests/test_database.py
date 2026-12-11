import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Application, ApplicationStatus, Opportunity, User, UserRole


def make_user(email="org@example.com", role=UserRole.ORGANIZER):
    return User(username="demo", email=email, password_hash="not-a-real-hash", role=role)


def make_opportunity(**kwargs):
    data = dict(title="Park cleanup", description="Help", category="Ecology", location="Campus")
    return Opportunity(**(data | kwargs))


@pytest.fixture
def records(db):
    organizer = make_user()
    student = make_user("student@example.com", UserRole.STUDENT)
    opportunity = make_opportunity(organizer=organizer)
    application = Application(student=student, opportunity=opportunity)
    db.add(application)
    db.commit()
    return organizer, student, opportunity, application


def test_user_creation(db):
    user = make_user()
    db.add(user)
    db.commit()
    assert user.id and user.created_at


def test_opportunity_creation(records):
    organizer, _, opportunity, _ = records
    assert opportunity.id and opportunity.organizer_id == organizer.id


def test_application_creation(records):
    _, student, opportunity, application = records
    assert application.status == "pending"
    assert application.completed_at is None
    assert (application.student_id, application.opportunity_id) == (student.id, opportunity.id)


def test_relationships_both_directions(db, records):
    organizer, student, opportunity, application = records
    second = make_opportunity(organizer=organizer)
    db.add(Application(student=student, opportunity=second))
    db.commit()
    db.expire_all()  # force reloading from PostgreSQL

    assert len(organizer.opportunities) == 2
    assert len(student.applications) == 2
    assert opportunity.applications == [application]
    assert opportunity.organizer == organizer
    assert application.student == student
    assert application.opportunity == opportunity


@pytest.mark.parametrize("status", list(ApplicationStatus))
def test_valid_statuses(db, records, status):
    application = records[3]
    application.status = status
    db.commit()
    db.refresh(application)
    assert application.status == status


def assert_rejected(db, obj, constraint):
    db.add(obj)
    with pytest.raises(IntegrityError) as error:
        db.commit()
    assert error.value.orig.diag.constraint_name == constraint
    db.rollback()


def test_duplicate_email_rejected(db, records):
    assert_rejected(db, make_user(), "uq_users_email")


def test_invalid_role_rejected(db):
    assert_rejected(db, make_user(role="admin"), "ck_users_role")


def test_invalid_status_rejected(db, records):
    application = records[3]
    application.status = "cancelled"
    assert_rejected(db, application, "ck_applications_status")


def test_missing_organizer_rejected(db):
    assert_rejected(db, make_opportunity(organizer_id=-1), "fk_opportunities_organizer_id_users")


def test_missing_student_rejected(db, records):
    obj = Application(student_id=-1, opportunity_id=records[2].id)
    assert_rejected(db, obj, "fk_applications_student_id_users")


def test_missing_opportunity_rejected(db, records):
    obj = Application(student_id=records[1].id, opportunity_id=-1)
    assert_rejected(db, obj, "fk_applications_opportunity_id_opportunities")


def test_missing_required_field_rejected(db, records):
    db.add(make_opportunity(title=None, organizer=records[0]))
    with pytest.raises(IntegrityError):
        db.commit()


def test_cannot_delete_opportunity_with_applications(db, records):
    db.delete(records[2])
    with pytest.raises(IntegrityError):
        db.commit()
