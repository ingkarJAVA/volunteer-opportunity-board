# Student 4 — API integration, UI states and verification

## My contribution

| File | What changed |
|---|---|
| frontend/api.js | Fetch API abstraction, request headers, JSON response/error parsing, sessionStorage and invalid-token handling |
| frontend/app.js | Verified login restoration and logout; real server-side search; loading, empty, retry, error and success states; safe DOM rendering; role-specific dashboards and duplicate-click protection |
| frontend/index.html | Load API client before UI code, password limit, retry controls and accessible loading status |
| app/main.py | Serve the existing frontend and backend together without cross-origin requests |
| app/routers/auth.py | GET /auth/me for backend-verified session restoration; upgrade legacy password hashes after login |
| app/routers/opportunities.py | Search and organizer filter, deterministic paging, transaction-protected duplicate-application validation |
| app/routers/applications.py | Lock applications during status decisions |
| app/security.py, requirements.txt | Argon2id for new accounts, legacy compatibility |
| tests/test_frontend_integration.py | Verify frontend assets and API contract, JWT restoration, filtering, duplicate conflict and Argon2 |
| scripts/ | DOM and optional real-browser integration smoke tests |
| README.md | Start instructions, routes, demo, tests, contribution table and AI assistance |

The existing Student 3 design, original database models/migration and ER diagram were preserved. Backend fixes were needed to make the integrated application satisfy the handbook rules; coordinate those changes with Student 2 before merging.

## How an action flows

Example: Apply to an opportunity.

1. The student clicks Apply now after opening the opportunity.
2. app.js disables the button and calls API.request.
3. api.js sends POST /opportunities/{id}/applications with Authorization: Bearer <token>.
4. FastAPI verifies the token and finds the user in PostgreSQL. The role check allows a student only.
5. The route locks the opportunity row while checking for an existing application, then inserts the pending application and commits.
6. The API returns 201 Created and the application object.
7. The JavaScript shows a success message and reloads My applications. On failure it shows an error instead.

Example: Reload after login.

1. The same browser tab still has the access token in sessionStorage.
2. JavaScript calls GET /auth/me with the token.
3. FastAPI verifies the JWT and retrieves the real user/role.
4. The correct dashboard appears. An invalid or expired token is cleared and the user must log in again.

## Verification checklist

Final verification: **28/28 API and database tests passed** on PostgreSQL 16.2. The DOM integration test passed against the running API and the backend-restart check passed; generated test records were cleaned up afterward. The full Chromium smoke test could not run because the browser binary download was unavailable.

| Check | Verification |
|---|---|
| Registration, login, invalid credentials and missing token | Automated API tests |
| Role and ownership checks, invalid status transitions and deletion conflict | Automated API tests |
| PostgreSQL schema, foreign keys and constraints | Automated DB tests |
| Frontend routes/static files, session API, server filters, duplicate applications | Student 4 integration tests |
| Registration/login, CRUD, apply, duplicate UI state, approve, complete, restored session, empty/error/retry/logout | DOM integration smoke test with actual HTTP requests and PostgreSQL |
| Persistence after backend restart | DOM smoke test runner (reads the completed application after restarting FastAPI) |
| Full Chromium browser flow, responsiveness and visual rendering | Run locally; browser download was unavailable in the verification environment |

The optional Chromium script covers actual registration and login, two roles, CRUD, application approval, completion/rejection, reload, backend restart, error/retry and logout. Before the defence, also visually inspect the site in desktop and mobile widths. Use separate demo accounts, not real personal data.

## Defence script (B1 English)

> My responsibility was Student 4, the integration between the frontend and the backend.
> I connected the interface to FastAPI using the Fetch API and async/await.
> When a user logs in, the backend returns a JWT. The frontend stores it for the current browser tab and sends it in the Authorization header for protected requests.
> The backend verifies the token and checks the user role and ownership.
> I also added loading, empty, success and error states. For example, if the server is unavailable, the UI shows an error and a Retry button.
> The organizer can create, edit and delete opportunities and manage applications. The student can apply and track the application status.
> I added integration tests and updated the README so another person can run the project.

## Submission reminders

- Keep .env and local editor history out of Git. If genuine secrets have previously been committed, coordinate credential rotation with the team; deleting the files in the latest commit does not remove them from Git history.
- The handbook calls for a GitLab repository, meaningful commits, contribution table with names and a defence presentation. The team must complete those submission steps.
- Student 2 should review the backend code organization against the handbook's separate service-layer recommendation/requirement; this integration preserves the existing router-based architecture rather than rewriting it.
- A production deployment is not included; the application runs locally as permitted by the brief.
