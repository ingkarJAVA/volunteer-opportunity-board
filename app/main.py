from fastapi import FastAPI

from app.routers import applications, auth, opportunities

app = FastAPI(title="Volunteer Opportunity Board API", version="1.0.0")
app.include_router(auth.router)
app.include_router(opportunities.router)
app.include_router(applications.router)


@app.get("/health", tags=["health"])
def health_check():
    return {"status": "ok"}
