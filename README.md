# Volunteer Opportunity Board

A FastAPI backend for a volunteer-opportunity board. PostgreSQL and SQLAlchemy models and migrations are provided by Student 1; the API uses those existing tables and does not create or alter the schema at runtime.

## Run locally

1. Create PostgreSQL databases named `volunteer_board` and `volunteer_board_test`.
2. Create a virtual environment and install dependencies:

   ```bash
   python -m venv .venv
   source .venv/bin/activate  # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env`. Set the database passwords and replace `SECRET_KEY` with a long random value. URL-encode special characters in database passwords.
4. Apply the database migration and start the API:

   ```bash
   alembic upgrade head
   uvicorn app.main:app --reload
   ```

5. Open `http://127.0.0.1:8000/docs` to try the API. `GET /health` is a simple health check.

Run automated tests with `pytest -v`. The test setup refuses to run unless `TEST_DATABASE_URL` points to the separate `volunteer_board_test` database.

## API overview

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | `/auth/register` | Public | Register a student or organizer |
| POST | `/auth/login` | Public | Receive a one-hour bearer access token |
| GET | `/opportunities` | Public | Browse, filter by category/location, and paginate |
| GET | `/opportunities/{id}` | Public | Read one opportunity |
| POST | `/opportunities` | Organizer | Create an opportunity as the signed-in organizer |
| PUT | `/opportunities/{id}` | Owning organizer | Update its text fields |
| DELETE | `/opportunities/{id}` | Owning organizer | Delete only when it has no applications |
| POST | `/opportunities/{id}/applications` | Student | Apply to an opportunity |
| GET | `/applications/me` | Student | View own applications |
| GET | `/opportunities/{id}/applications` | Owning organizer | Review applications for own opportunity |
| PATCH | `/applications/{id}/decision` | Owning organizer | Approve, reject, or complete an application |

Register and log in through `/docs`, then click **Authorize** and enter the returned token as `Bearer <token>`.

## Business rules

- Passwords are stored as salted PBKDF2-HMAC-SHA256 hashes. `password_hash` is never part of an API response.
- Emails are lowercased before registration and login. The database enforces unique email addresses; usernames are not unique in the current schema.
- Only organizers create opportunities. Organizers can edit, delete, and review applications only for opportunities they own.
- Only students apply. A student cannot apply to an opportunity they organize.
- Applications start as `pending`. The owning organizer can move them to `approved` or `rejected`; only `approved` can move to `completed`. Completion records `completed_at` in UTC. Rejected and completed applications are terminal.
- The current database allows a student to apply more than once to the same opportunity. The team has not yet decided whether to prohibit duplicates.
- An opportunity with applications cannot be deleted; the API returns `409 Conflict` and leaves the records intact.
- Public registration accepts either `student` or `organizer` for coursework demonstration. A real public service would need an organizer approval or invitation process instead of self-selected privileges.
- API errors return standard HTTP status codes (`401`, `403`, `404`, `409`, `422`) with a short detail message.

## AI assistance

AI was used to help draft backend API code, validation, documentation, and API tests. The team reviewed and should be prepared to explain and maintain the submitted code.

## Division of work

- Student 1: PostgreSQL setup, SQLAlchemy models, Alembic migration, ER diagram, and database tests.
- Student 2: FastAPI endpoints, authentication, business rules, ownership checks, and API tests.
- Student 3: Frontend pages, forms, responsive styling, and accessibility.
- Student 4: Frontend/API integration, UI states, integration checks, and README coordination.
