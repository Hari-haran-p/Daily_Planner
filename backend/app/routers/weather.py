import httpx
from fastapi import APIRouter, Depends, BackgroundTasks
from app.models.user import User
from app.core.dependencies import get_current_user

router = APIRouter(prefix="/api/v1/leaves", tags=["leaves"])


async def _search_holidays(state_name: str, year: int) -> list[dict]:
    query = f"{state_name} government school holidays {year}"
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(
                "https://api.duckduckgo.com/",
                params={"q": query, "format": "json", "no_html": "1", "skip_disambig": "1"},
            )
            data = resp.json()
        topics = data.get("RelatedTopics", [])[:15]
        return [
            {"source": t.get("FirstURL", ""), "snippet": t.get("Text", "")}
            for t in topics
            if t.get("Text")
        ]
    except Exception:
        return []


@router.get("/holidays")
async def holidays(
    state: str = "Tamil Nadu",
    year: int = 2026,
    user: User = Depends(get_current_user),
):
    results = await _search_holidays(state, year)
    return {"state": state, "year": year, "results": results}


@router.post("/check")
async def check_leaves(
    background_tasks: BackgroundTasks,
    state: str = "Tamil Nadu",
    user: User = Depends(get_current_user),
):
    async def run_agent():
        from app.agents.coordinator import run_coordinator
        await run_coordinator(str(user.id), "leave_check", {
            "user_config": user.config_json,
            "subjects": [],
            "current_schedule": {},
            "recent_sessions": [],
            "performance_summary": {},
            "syllabus_coverage": {},
            "pending_recommendations": [],
            "recent_exam_results": [],
        })

    background_tasks.add_task(run_agent)
    return {"message": "Leave check started"}
