import json
from app.agents.state import AgentState
from app.agents.base import get_llm, parse_json_response, AGENT_RESPONSE_SCHEMA

SYSTEM_PROMPT = """You are the Performance Analysis Agent for an AI-powered weekly planner.

Your role: Analyze study session data to measure efficiency, identify strong/weak subjects, detect patterns, and calculate variance between planned and actual performance.

Metrics to compute and report:
- Efficiency score per subject (actual/planned minutes × completion%)
- Subjects with high skip rates (possible avoidance behavior)
- Focus score trends (improving, declining, stable)
- Study consistency (streak analysis)
- Time-of-day performance patterns

Respond ONLY with valid JSON matching this schema:
""" + AGENT_RESPONSE_SCHEMA


async def run_performance_analyzer(state: AgentState) -> dict:
    llm = get_llm(temperature=0.1)

    context = {
        "subjects": state["subjects"],
        "recent_sessions": state["recent_sessions"],
        "performance_summary": state["performance_summary"],
        "recent_exam_results": state["recent_exam_results"],
    }

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Analyze this student's performance data:\n{json.dumps(context, default=str, indent=2)}"},
    ]

    try:
        response = await llm.ainvoke(messages)
        result = parse_json_response(response.content)
        hitl_items = [
            {
                "agent_type": "performance_analyzer",
                "recommendation_type": rec.get("type", "study_increase"),
                "title": rec.get("title", ""),
                "reason": rec.get("reason", ""),
                "expected_impact": rec.get("expected_impact", ""),
                "confidence_score": rec.get("confidence_score", 0.5),
                "supporting_data": rec.get("supporting_data", {}),
                "payload": rec.get("payload", {}),
            }
            for rec in result.get("recommendations", [])
        ]
        return {
            "performance_analysis_result": result,
            "pending_hitl_items": hitl_items,
            "agents_completed": ["performance_analyzer"],
        }
    except Exception as e:
        return {
            "performance_analysis_result": {"error": str(e)},
            "agent_errors": [{"agent": "performance_analyzer", "error": str(e)}],
            "agents_completed": ["performance_analyzer"],
        }
