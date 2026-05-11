import json
from app.agents.state import AgentState
from app.agents.base import get_llm, parse_json_response, AGENT_RESPONSE_SCHEMA

SYSTEM_PROMPT = """You are the Performance Prediction Agent for an AI-powered weekly planner.

Your role: Predict pass/fail probability and expected marks for each subject based on study patterns, exam results, syllabus coverage, and learning efficiency.

For each subject provide:
- pass_probability: 0.0–1.0
- expected_marks: numeric estimate
- predicted_label: "pass" | "fail" | "borderline"
- key_risk_factors: list of factors pulling probability down
- recommended_actions: specific steps to improve

Respond with recommendations in the standard schema. Include predictions in supporting_data.
""" + AGENT_RESPONSE_SCHEMA


def compute_base_pass_probability(perf: dict) -> float:
    """Simple heuristic before LLM refinement."""
    efficiency = perf.get("efficiency_score", 50) / 100
    completion = perf.get("completion_rate", 50) / 100
    exam_avg = perf.get("exam_average", 50) / 100
    coverage = perf.get("syllabus_coverage", 50) / 100
    return round(0.3 * exam_avg + 0.3 * efficiency + 0.2 * coverage + 0.2 * completion, 3)


async def run_performance_predictor(state: AgentState) -> dict:
    llm = get_llm(temperature=0.1)

    context = {
        "subjects": state["subjects"],
        "performance_summary": state["performance_summary"],
        "recent_exam_results": state["recent_exam_results"],
        "syllabus_coverage": state["syllabus_coverage"],
        "recent_sessions": state["recent_sessions"][-30:],
    }

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Predict performance for each subject:\n{json.dumps(context, default=str, indent=2)}"},
    ]

    try:
        response = await llm.ainvoke(messages)
        result = parse_json_response(response.content)
        hitl_items = [
            {
                "agent_type": "performance_predictor",
                "recommendation_type": "study_increase",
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
            "performance_prediction_result": result,
            "pending_hitl_items": hitl_items,
            "agents_completed": ["performance_predictor"],
        }
    except Exception as e:
        return {
            "performance_prediction_result": {"error": str(e)},
            "agent_errors": [{"agent": "performance_predictor", "error": str(e)}],
            "agents_completed": ["performance_predictor"],
        }
