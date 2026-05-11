from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import auth, users, subjects, schedules, tasks, study_sessions, recommendations, analytics, syllabus, exams, websocket
from app.routers import weather as leaves_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.database import engine, Base
    import app.models  # noqa: F401 — ensures all models are registered
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    from app.services.task_monitor import start_scheduler, stop_scheduler
    start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(
    title="AI Daily Planner API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(subjects.router)
app.include_router(schedules.router)
app.include_router(tasks.router)
app.include_router(study_sessions.router)
app.include_router(recommendations.router)
app.include_router(analytics.router)
app.include_router(syllabus.router)
app.include_router(exams.router)
app.include_router(leaves_router.router)
app.include_router(websocket.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
