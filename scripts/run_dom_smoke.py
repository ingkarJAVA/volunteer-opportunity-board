"""Run DOM tests with real FastAPI/PostgreSQL, then verify persistence after restart."""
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
from sqlalchemy import create_engine, delete, select
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")
url = os.environ.get("TEST_DATABASE_URL", "")
if not url or make_url(url).database != "volunteer_board_test":
    raise SystemExit("TEST_DATABASE_URL must point to volunteer_board_test.")
os.environ["DATABASE_URL"] = url
os.environ["SECRET_KEY"] = secrets.token_urlsafe(48)
tag = uuid4().hex[:12]
os.environ["SMOKE_TAG"] = tag

from app.models import Application, Opportunity, User  # noqa: E402

with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
os.environ["SMOKE_PORT"] = str(port)
base = f"http://127.0.0.1:{port}"


def stop(process):
    if process is not None and process.poll() is None:
        process.terminate()
        process.wait(timeout=15)


def start():
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
    )
    try:
        for _ in range(100):
            if proc.poll() is not None:
                raise RuntimeError("FastAPI exited.")
            try:
                if httpx.get(base + "/health", timeout=1, trust_env=False).status_code == 200:
                    return proc
            except httpx.HTTPError:
                pass
            time.sleep(.1)
        raise RuntimeError("FastAPI failed to start.")
    except BaseException:
        stop(proc)
        raise


subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT, check=True)
engine = create_engine(url)
server = None
owner_email = f"organizer-{tag}@example.com"
student_email = f"student-{tag}@example.com"
try:
    server = start()
    subprocess.run(["node", str(ROOT / "scripts/dom_smoke.cjs")], cwd=ROOT, check=True)
    token = httpx.post(base + "/auth/login", trust_env=False, json={
        "email": student_email, "password": "demo-test-password",
    }).json()["access_token"]
    stop(server)
    server = start()
    response = httpx.get(base + "/applications/me", trust_env=False, headers={"Authorization": f"Bearer {token}"})
    response.raise_for_status()
    assert len(response.json()) == 1 and response.json()[0]["status"] == "completed"
    print("Backend restart persistence check passed.")
finally:
    stop(server)
    with engine.begin() as conn:
        ids = select(User.id).where(User.email.in_([owner_email, student_email]))
        opp_ids = select(Opportunity.id).where(Opportunity.organizer_id.in_(ids))
        conn.execute(delete(Application).where(
            Application.student_id.in_(ids) | Application.opportunity_id.in_(opp_ids)
        ))
        conn.execute(delete(Opportunity).where(Opportunity.organizer_id.in_(ids)))
        conn.execute(delete(User).where(User.email.in_([owner_email, student_email])))
    engine.dispose()
