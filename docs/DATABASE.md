# Database layer (Student 1)

## Setup (pgAdmin 4 + VS Code, Python 3.11+)
1. In pgAdmin 4 open your server (host `localhost`, port `5432`, user `postgres`). If it is not listed: right-click Servers, Register, Server, and enter those values.
2. Right-click Databases, Create, Database: `volunteer_board`. Repeat for `volunteer_board_test`.
3. Open the project folder in VS Code, open a terminal:
```
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # macOS/Linux: cp .env.example .env
```
4. Put your password in `.env`. Special characters must be URL-encoded (`@` is `%40`).
5. Run `alembic upgrade head`, then in pgAdmin refresh volunteer_board, Schemas, public, Tables.

## Migrations
```
alembic upgrade head                          # apply
alembic downgrade -1                          # reverse one (deletes that data!)
alembic revision --autogenerate -m "message"  # after changing a model; review the file
alembic current                               # show applied revision
alembic check                                 # do models and database match?
```

## Tests
`pytest -v`. They only run against `volunteer_board_test`, apply the migration there, and roll back each test's data.

## Tables
| Table | Columns | Keys |
|---|---|---|
| users | id, username, email, password_hash, role, created_at | PK id; unique email |
| opportunities | id, title, description, category, location, organizer_id, created_at, updated_at | PK id; FK organizer_id to users.id |
| applications | id, student_id, opportunity_id, status, applied_at, completed_at | PK id; FK student_id to users.id; FK opportunity_id to opportunities.id |

## For Student 2
```python
from fastapi import Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User, UserRole, Opportunity, Application, ApplicationStatus

def endpoint(db: Session = Depends(get_db)): ...
```
- Call `db.commit()` after changes. Do not call `Base.metadata.create_all()`; use Alembic.
- Pydantic response schemas need `model_config = ConfigDict(from_attributes=True)`. Never return `password_hash`.
- The database does NOT enforce these; the backend must:
  - only `approved` can become `completed` (set `completed_at` at the same time);
  - applicants cannot approve their own applications;
  - only organizers create opportunities, only students apply;
  - only the owning organizer edits, deletes or decides.
- Deleting an opportunity that has applications raises `IntegrityError`.
- Validate text lengths in Pydantic to match the column sizes.

## Team decisions needed
1. Duplicate applications are prohibited by the API using a locked opportunity row and a duplicate check inside the transaction. Direct database writes must respect the same rule.
2. Deleting an opportunity with applications: currently blocked. Alternative: cascade.
3. Should usernames be unique? Currently not.
4. Email uniqueness is case-sensitive: the backend lowercases emails.

## Defence notes
- **Model**: a Python class mapped to a table; an object is a row.
- **Primary key** identifies a row. **Foreign key** must point to an existing row.
- **One-to-many**: one organizer, many opportunities. Applications link students and opportunities (many-to-many with its own data).
- **relationship / back_populates**: lets you write `opportunity.organizer` and keeps both sides in step. It adds no column.
- **Mapped / mapped_column**: the type hint and column settings. `Mapped[datetime | None]` means nullable.
- **CHECK constraint**: limits role and status values. It sees only the new row, not the old status, so it cannot enforce "approved before completed".
- **Engine** manages connections; a **Session** is one unit of work; `get_db` closes it after each request.
- **Alembic**: version control for the schema; `upgrade` and `downgrade` move between versions.
- **TYPE_CHECKING imports** avoid circular imports between models.
- **passive_deletes="all"**: SQLAlchemy leaves child rows alone, so PostgreSQL blocks the delete.
- **Indexes** on foreign keys and category speed up joins and the category filter.
- **Test isolation**: each test runs in a transaction that is rolled back.
