import json
from app.agents.state import AgentState
from app.agents.base import get_llm, parse_json_response, AGENT_RESPONSE_SCHEMA

SYSTEM_PROMPT = """You are the Adaptive Learning Intelligence Agent for an AI-powered weekly planner.

Your role: Learn the student's optimal study behavior patterns from session data. Detect best study hours, ideal session durations, burnout risk, and concentration patterns.

Analyze:
- Which hours of day produce best focus scores per subject
- Optimal session duration before performance drops (via focus_score trend within sessions)
- Burnout signals: consecutive high-intensity days, declining focus scores, increasing skip rates
- Productivity by day of week

Output recommendations for personalized study timing and session length adjustments.
Burnout risk score should be 0.0–1.0. Score > 0.7 triggers a burnout_warning recommendation type.

Respond ONLY with valid JSON matching this schema:
""" + AGENT_RESPONSE_SCHEMA


async def run_adaptive_learning(state: AgentState) -> dict:
    llm = get_llm(temperature=0.2)  

    context = {
        "recent_sessions": state["recent_sessions"],
        "performance_summary": state["performance_summary"],
        "user_config": state["user_config"],
        "subjects": state["subjects"],
    }

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Analyze learning patterns and detect burnout risk:\n{json.dumps(context, default=str, indent=2)}"},
    ]

    try:
        response = await llm.ainvoke(messages)
        result = parse_json_response(response.content)
        hitl_items = [
            {
                "agent_type": "adaptive_learning",
                "recommendation_type": rec.get("type", "schedule_change"),
                "title": rec.get("title", ""),
                "reason": rec.get("reason", ""),
                "expected_impact": rec.get("expected_impact", ""),
                "confidence_score": rec.get("confidence_score", 0.6),
                "supporting_data": rec.get("supporting_data", {}),
                "payload": rec.get("payload", {}),
            }
            for rec in result.get("recommendations", [])
        ]
        return {
            "adaptive_learning_result": result,
            "pending_hitl_items": hitl_items,
            "agents_completed": ["adaptive_learning"],
        }
    except Exception as e:
        return {
            "adaptive_learning_result": {"error": str(e)},
            "agent_errors": [{"agent": "adaptive_learning", "error": str(e)}],
            "agents_completed": ["adaptive_learning"],
        }
