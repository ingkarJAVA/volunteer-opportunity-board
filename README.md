# Volunteer Opportunity Board — Voluntr

CSS 225 final project, topic 8. A responsive HTML/CSS/vanilla JavaScript application connected to a FastAPI backend, SQLAlchemy and PostgreSQL. A student can browse opportunities and apply; an organizer can create and manage opportunities, review applications, approve or reject them and confirm completion. The UI uses real API data, not hardcoded opportunity lists.

## 1. Run locally

Requirements: Python 3.11+ and PostgreSQL. No Node.js or frontend build is needed for the application.

### Database setup

Create two separate databases in pgAdmin or via psql:

```sql
CREATE DATABASE volunteer_board;
CREATE DATABASE volunteer_board_test;
```

Use your own PostgreSQL username and password (do not commit them).

### Windows (PowerShell)

Open the project folder in VS Code and run:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

If PowerShell blocks activation, you can use `.\.venv\Scripts\python.exe` instead of `python` for commands.

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

### Configure and launch

Edit the new `.env` file:
- Set both PostgreSQL connection URLs using your local database credentials (URL-encode special characters in the password).
- Generate a private JWT secret with `python -c "import secrets; print(secrets.token_urlsafe(48))"` and paste the output into `SECRET_KEY`.

Then run:

```bash
python -m alembic upgrade head
python -m uvicorn app.main:app --reload
```

- **Website:** http://127.0.0.1:8000/
- **Swagger:** http://127.0.0.1:8000/docs
- **Health check:** http://127.0.0.1:8000/health

FastAPI serves `frontend/index.html` and mounts the CSS/JavaScript under `/static`. The page and API share the same origin, so no Live Server, CORS workaround or hardcoded backend URL is needed.

## 2. Demonstration

1. Register an Organizer account and sign in.
2. In **My dashboard**, create an opportunity (title, description, category and location), edit it, and check the Explore list.
3. Register a Student account in a second browser window or sign out first.
4. Search or filter for the opportunity, open its details, and apply. Check **My applications**.
5. Back as the organizer, open the dashboard and select **Applications** for the opportunity.
6. Approve a pending application, then choose **Mark completed**. Alternatively reject a pending application.
7. Sign in as the student to see the new status. Refresh the page and restart the backend to verify persistence.
8. Create a separate opportunity with no applications and delete it. Try deleting an opportunity with applications (must return a conflict).

Registration uses different roles for this coursework demo. Never use real personal data for the demonstration.

## 3. API overview

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | `/auth/register` | Public | Register a student or organizer |
| POST | `/auth/login` | Public | Return signed one-hour access token and public user |
| GET | `/auth/me` | Authenticated | Verify token and restore current user |
| GET | `/opportunities` | Public | List, search, category/location/organizer filter, paginate |
| GET | `/opportunities/{id}` | Public | Read one opportunity |
| POST | `/opportunities` | Organizer | Create opportunity |
| PUT | `/opportunities/{id}` | Owning organizer | Update opportunity |
| DELETE | `/opportunities/{id}` | Owning organizer | Delete when it has no applications |
| POST | `/opportunities/{id}/applications` | Student | Submit application |
| GET | `/applications/me` | Student | Retrieve own applications |
| GET | `/opportunities/{id}/applications` | Owning organizer | List applications |
| PATCH | `/applications/{id}/decision` | Owning organizer | Approve, reject or complete |

For Swagger, use **Authorize** with the raw access token returned by login; the HTTP Bearer scheme adds the Bearer prefix.

## 4. Frontend integration

- `frontend/api.js`: asynchronous Fetch wrapper, Bearer header, JSON/HTTP error handling, tab-scoped token storage and expired-session handling.
- `frontend/app.js`: registration, login, logout, session verification, opportunity CRUD, pagination and search, role-based dashboards, application decisions, loading/empty/success/error UI, retry and disabled submit buttons.
- `frontend/index.html` and `styles.css`: responsive interface from Student 3, kept and connected.
- No passwords or application data are saved in browser storage. Only the token is stored in sessionStorage for refresh in the same tab. Logout discards the token locally; existing issued JWTs expire after one hour. Authorization is enforced by the backend, not by hidden UI controls.

## 5. Tests

Ensure `TEST_DATABASE_URL` points to a dedicated, initially empty `volunteer_board_test` database, not the development database. Run:

```bash
python -m pytest -v
```

Tests apply real migrations and roll back each test transaction.

Optional DOM integration test (Node.js 22+ is only needed for testing):

```bash
npm install --no-save --package-lock=false jsdom
python scripts/run_dom_smoke.py
```

This runs the real UI JavaScript in a simulated DOM with actual HTTP requests to FastAPI and PostgreSQL, tests two account roles and CRUD/applications, and verifies data after restarting the backend. It cleans up only its generated test records.

Optional real Chromium browser smoke test:

```bash
python -m pip install -r requirements-browser.txt
python -m playwright install chromium
python scripts/browser_smoke.py
```

This starts a local FastAPI server using the test database and cleans up its own test accounts. See [Student 4 testing and defence notes](docs/STUDENT4.md) for the verification status and manual checklist.

## 6. Business rules and security

- New passwords use Argon2id hashing (legacy PBKDF2 records are accepted and upgraded on successful login).
- The API validates JWT signature and expiry, loads the user from PostgreSQL and checks role and record ownership.
- Emails are normalized and unique. Usernames are not required to be unique.
- Only organizers create; only the owning organizer edits/deletes/reviews. Only students apply.
- Duplicate applications are blocked by a backend check inside a transaction holding a PostgreSQL row lock on the opportunity.
- Valid application transitions: pending → approved/rejected; approved → completed. A row lock serializes concurrent decisions. Completion records its timestamp; rejected/completed are terminal.
- An opportunity with applications cannot be deleted (409).
- Public registration supports both roles for coursework; production deployment would need organizer verification and HTTPS.
- API errors return useful HTTP status codes and messages. Text displayed in the UI uses textContent.
- Keep `.env`, secrets and local editor history out of Git. Use `.env.example` only for placeholders.

## 7. Database and project documents

- [Database setup and schema](docs/DATABASE.md)
- [ER diagram](docs/ERD.png) and [ERD description](docs/ERD.md)
- [Student 4 integration and defence plan](docs/STUDENT4.md)

## 8. Contribution table

| Student | Primary responsibilities |
|---|---|
| Student 1 | PostgreSQL setup, SQLAlchemy models, Alembic migration, ER diagram and database tests |
| Student 2 | FastAPI endpoints, authentication, business rules, ownership checks and API tests |
| Student 3 | Frontend pages, forms, responsive styling and accessibility |
| Student 4 | API client, JWT browser session, CRUD/workflow integration, UI states, integration tests and README coordination; integration-related backend fixes |

Add the actual names before submission. The table records assigned/implemented areas, not an assertion that every student has personally reviewed all code.

## 9. Significant AI assistance

AI assisted with the initial backend and frontend implementation, and with the Student 4 integration, API error handling, session restoration, security compatibility fixes, automated integration tests and documentation. Each team member should review, understand, test and explain the code before submission. The team should verify the final submitted GitLab repository/merge requests and presentation.
