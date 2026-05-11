import json
import httpx
from app.agents.state import AgentState
from app.agents.base import get_llm, parse_json_response, AGENT_RESPONSE_SCHEMA

SYSTEM_PROMPT = """You are the Leave & Holiday Agent for an AI-powered weekly planner.

Your role: Given a list of upcoming public holidays or school leaves (searched from the web), identify which dates fall within the user's schedule and propose adjusted study plans to compensate for lost study time.

Rules:
- Public holidays and official school leaves are schedule disruptions
- Suggest moving high-priority topics to adjacent available days
- Never exceed user_config max_session_minutes in a compensating session
- Mark all proposed changes as requiring human approval

Respond ONLY with valid JSON matching this schema:
""" + AGENT_RESPONSE_SCHEMA


async def _search_holidays(state_name: str = "Tamil Nadu", year: int = 2025) -> list[dict]:
    """Search public holidays from the Indian government holiday list via DuckDuckGo."""
    query = f"{state_name} school holidays {year} list site:*.gov.in OR site:education.gov.in OR site:holidays.gov"
    url = "https://api.duckduckgo.com/"
    params = {"q": query, "format": "json", "no_html": "1", "skip_disambig": "1"}
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(url, params=params)
            data = resp.json()
        # Extract any related topics as holiday hints
        topics = data.get("RelatedTopics", [])[:10]
        return [{"source": t.get("FirstURL", ""), "snippet": t.get("Text", "")} for t in topics if t.get("Text")]
    except Exception:
        return []


async def run_leave_agent(state: AgentState) -> dict:
    llm = get_llm(temperature=0.2)

    user_config = state.get("user_config") or {}
    state_name = user_config.get("state", "Tamil Nadu")
    from datetime import date
    year = date.today().year

    holiday_snippets = await _search_holidays(state_name, year)

    context = {
        "user_config": user_config,
        "current_schedule": state.get("current_schedule", {}),
        "subjects": state.get("subjects", []),
        "holiday_search_results": holiday_snippets,
        "state": state_name,
        "year": year,
    }

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Identify upcoming leaves/holidays for {state_name} students and suggest schedule adjustments:\n"
                + json.dumps(context, default=str, indent=2)
            ),
        },
    ]

    try:
        response = await llm.ainvoke(messages)
        result = parse_json_response(response.content)
        hitl_items = [
            {
                "agent_type": "leave",
                "recommendation_type": rec.get("type", "schedule_change"),
                "title": rec.get("title", ""),
                "reason": rec.get("reason", ""),
                "expected_impact": rec.get("expected_impact", ""),
                "confidence_score": rec.get("confidence_score", 0.7),
                "supporting_data": rec.get("supporting_data", {}),
                "payload": rec.get("payload", {}),
            }
            for rec in result.get("recommendations", [])
        ]
        return {
            "weather_leave_result": result,
            "pending_hitl_items": hitl_items,
            "agents_completed": ["leave"],
        }
    except Exception as e:
        return {
            "weather_leave_result": {"error": str(e)},
            "agent_errors": [{"agent": "leave", "error": str(e)}],
            "agents_completed": ["leave"],
        }
