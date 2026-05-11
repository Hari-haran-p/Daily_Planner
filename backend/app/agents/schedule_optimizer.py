import json
from app.agents.state import AgentState
from app.agents.base import get_llm, parse_json_response, AGENT_RESPONSE_SCHEMA

SYSTEM_PROMPT = """You are the Schedule Optimization Agent for an AI-powered weekly planner for high school students.

Your role: Analyze the student's current schedule and performance data, then generate recommendations to optimize weekly study distribution.

Rules:
- Never schedule study during sleep, lunch, or fixed break windows from user_config
- Minimum session granularity: 10 minutes
- Reduce time on strong subjects (efficiency > 85%), increase on weak ones (< 60%)
- Balance workload across weekdays; avoid overloading any single day
- Do not re-recommend changes rejected in recent pending_recommendations

Respond ONLY with valid JSON matching this schema:
""" + AGENT_RESPONSE_SCHEMA


async def run_schedule_optimizer(state: AgentState) -> dict:
    llm = get_llm(temperature=0.2)

    context = {
        "user_config": state["user_config"],
        "subjects": state["subjects"],
        "current_schedule": state["current_schedule"],
        "performance_summary": state["performance_summary"],
        "recent_sessions": state["recent_sessions"][-20:],
        "recently_rejected": [
            r for r in state["pending_recommendations"]
            if r.get("status") == "rejected"
        ],
    }

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Analyze and optimize this student's schedule:\n{json.dumps(context, default=str, indent=2)}"},
    ]

    try:
        response = await llm.ainvoke(messages)
        result = parse_json_response(response.content)
        hitl_items = []
        for rec in result.get("recommendations", []):
            hitl_items.append({
                "agent_type": "schedule_optimizer",
                "recommendation_type": rec.get("type", "schedule_change"),
                "title": rec.get("title", ""),
                "reason": rec.get("reason", ""),
                "expected_impact": rec.get("expected_impact", ""),
                "confidence_score": rec.get("confidence_score", 0.5),
                "supporting_data": rec.get("supporting_data", {}),
                "payload": rec.get("payload", {}),
            })
        return {
            "schedule_optimization_result": result,
            "pending_hitl_items": hitl_items,
            "agents_completed": ["schedule_optimizer"],
        }
    except Exception as e:
        return {
            "schedule_optimization_result": {"error": str(e)},
            "agent_errors": [{"agent": "schedule_optimizer", "error": str(e)}],
            "agents_completed": ["schedule_optimizer"],
        }
