from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.routers import applications, auth, opportunities

app = FastAPI(title="Volunteer Opportunity Board API", version="1.0.0")
app.include_router(auth.router)
app.include_router(opportunities.router)
app.include_router(applications.router)

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.get("/", include_in_schema=False)
def frontend():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/health", tags=["health"])
def health_check():
    return {"status": "ok"}
