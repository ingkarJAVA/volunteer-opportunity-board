"""Optional real-browser smoke test for Student 4; uses only volunteer_board_test."""
import os
import secrets
import socket
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4

import httpx
from dotenv import load_dotenv
from playwright.sync_api import expect, sync_playwright
from sqlalchemy import create_engine, delete, select
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")
url = os.environ.get("TEST_DATABASE_URL", "")
if not url or make_url(url).database != "volunteer_board_test":
    raise SystemExit("Set TEST_DATABASE_URL to volunteer_board_test first.")

os.environ["DATABASE_URL"] = url
os.environ["SECRET_KEY"] = secrets.token_urlsafe(48)
from app.models import Application, Opportunity, User  # noqa: E402

tag = uuid4().hex[:10]
owner_email = f"org-{tag}@example.com"
student_email = f"student-{tag}@example.com"
title = f"Cleanup {tag}"
edited = f"Edited cleanup {tag}"
reject_title = f"Reject demo {tag}"
delete_title = f"Delete demo {tag}"
password = "test-password-123"

with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
base_url = f"http://127.0.0.1:{port}"


def launch_server():
    process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
    )
    try:
        for _ in range(100):
            if process.poll() is not None:
                raise RuntimeError("FastAPI stopped unexpectedly.")
            try:
                if httpx.get(base_url + "/health", timeout=1, trust_env=False).status_code == 200:
                    return process
            except httpx.HTTPError:
                pass
            time.sleep(.1)
        raise RuntimeError("FastAPI did not become ready.")
    except BaseException:
        stop_server(process)
        raise


def stop_server(process):
    if process is not None and process.poll() is None:
        process.terminate()
        process.wait(timeout=15)


def sign_up_and_login(page, email, role):
    page.locator("#open-auth").click()
    page.locator("#tab-register").click()
    page.locator("#auth-name").fill(role)
    page.locator("#auth-role").select_option(role)
    page.locator("#auth-email").fill(email)
    page.locator("#auth-password").fill(password)
    page.locator("#auth-submit").click()
    expect(page.locator("#auth-title")).to_have_text("Log in to continue")
    page.locator("#auth-password").fill("wrong-password")
    page.locator("#auth-submit").click()
    expect(page.locator("#auth-error")).to_contain_text("Incorrect")
    page.locator("#auth-password").fill(password)
    page.locator("#auth-submit").click()
    expect(page.locator("#logout")).to_be_visible()
    expect(page.locator("#user-label")).to_contain_text(role)


def create(page, opportunity_title):
    page.locator("#new-opportunity").click()
    page.locator("#edit-title").fill(opportunity_title)
    page.locator("#edit-category").fill(f"Environment {tag}")
    page.locator("#edit-location").fill("SDU Campus")
    page.locator("#edit-description").fill("Demonstration opportunity")
    page.locator("#save-opportunity").click()
    expect(page.locator("#editor-dialog")).not_to_be_visible()
    expect(page.locator("#dashboard-content")).to_contain_text(opportunity_title)


def dashboard_row(page, opportunity_title):
    return page.locator("#dashboard-content tr").filter(has_text=opportunity_title)


def search(page, keyword):
    page.locator("#search-input").fill(keyword)
    page.locator("#filter-form button[type=submit]").click()
    expect(page.locator("#list-status")).to_have_text("")


def apply(page, opportunity_title):
    search(page, opportunity_title)
    card = page.locator(".opportunity-card").filter(has_text=opportunity_title)
    expect(card).to_have_count(1)
    card.get_by_role("button", name="View details").click()
    page.get_by_role("button", name="Apply now").click()
    expect(page.locator("#details-dialog")).not_to_be_visible()
    expect(page.locator("#dashboard-content")).to_contain_text(opportunity_title)


subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT, check=True)
engine = create_engine(url)
server = None
try:
    server = launch_server()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        organizer = browser.new_page()
        student = browser.new_page()
        for page in (organizer, student):
            page.goto(base_url)
            expect(page.locator("#list-status")).to_have_text("")
        sign_up_and_login(organizer, owner_email, "organizer")
        expect(organizer.locator("#dashboard-content")).to_contain_text("No opportunities published")
        create(organizer, title)
        dashboard_row(organizer, title).get_by_role("button", name="Edit", exact=True).click()
        organizer.locator("#edit-title").fill(edited)
        organizer.locator("#save-opportunity").click()
        expect(dashboard_row(organizer, edited)).to_have_count(1)
        create(organizer, reject_title)
        create(organizer, delete_title)
        organizer.once("dialog", lambda dialog: dialog.accept())
        dashboard_row(organizer, delete_title).get_by_role("button", name="Delete").click()
        expect(organizer.locator("#toast")).to_have_text("Opportunity deleted.")
        expect(dashboard_row(organizer, delete_title)).to_have_count(0)

        sign_up_and_login(student, student_email, "student")
        expect(student.locator("#dashboard-content")).to_contain_text("No applications yet")
        expect(student.locator("#new-opportunity")).not_to_be_visible()
        apply(student, edited)
        # Reopened detail must show a disabled duplicate-application control.
        student.locator(".opportunity-card").filter(has_text=edited).get_by_role("button", name="View details").click()
        expect(student.get_by_role("button", name="Already applied")).to_be_disabled()
        student.locator("#details-dialog .close-dialog").click()
        apply(student, reject_title)

        # Reload must restore the session using /auth/me.
        student.reload()
        expect(student.locator("#logout")).to_be_visible()
        expect(student.locator("#dashboard-content")).to_contain_text(edited)
        dashboard_row(organizer, edited).get_by_role("button", name="Applications").click()
        expect(organizer.get_by_role("button", name="Mark completed")).to_have_count(0)
        organizer.get_by_role("button", name="Approve", exact=True).click()
        organizer.get_by_role("button", name="Mark completed").click()
        expect(organizer.locator("#dashboard-content")).to_contain_text("completed")
        organizer.get_by_role("button", name="Back to my opportunities").click()
        dashboard_row(organizer, reject_title).get_by_role("button", name="Applications").click()
        organizer.get_by_role("button", name="Reject", exact=True).click()
        expect(organizer.locator("#dashboard-content")).to_contain_text("rejected")

        # Restart the backend, keeping the database and test-only JWT key.
        stop_server(server)
        server = launch_server()
        student.reload()
        expect(dashboard_row(student, edited)).to_contain_text("completed")
        expect(dashboard_row(student, reject_title)).to_contain_text("rejected")
        search(student, "nonexistent-" + tag)
        expect(student.locator("#opportunity-grid")).to_contain_text("No matching opportunities")

        # Simulated failed network request, then retry with the real backend.
        pattern = "**/opportunities?*"
        student.route(pattern, lambda route: route.abort())
        student.locator("#clear-filters").click()
        expect(student.locator("#list-status")).to_contain_text("Cannot connect")
        student.unroute(pattern)
        student.locator("#retry-list").click()
        expect(student.locator("#list-status")).to_have_text("")
        student.locator("#logout").click()
        student.reload()
        expect(student.locator("#open-auth")).to_be_visible()
        expect(student.locator("#dashboard")).not_to_be_visible()
        browser.close()
    print("Browser smoke test passed: CRUD, two roles, workflow, reload, restart, retry and logout.")
finally:
    stop_server(server)
    # Remove only records created by these two uniquely named test accounts.
    with engine.begin() as connection:
        ids = select(User.id).where(User.email.in_([owner_email, student_email]))
        opp_ids = select(Opportunity.id).where(Opportunity.organizer_id.in_(ids))
        connection.execute(delete(Application).where(
            Application.student_id.in_(ids) | Application.opportunity_id.in_(opp_ids)
        ))
        connection.execute(delete(Opportunity).where(Opportunity.organizer_id.in_(ids)))
        connection.execute(delete(User).where(User.email.in_([owner_email, student_email])))
    engine.dispose()
