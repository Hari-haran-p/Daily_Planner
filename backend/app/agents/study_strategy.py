import json
from app.agents.state import AgentState
from app.agents.base import get_llm, parse_json_response, AGENT_RESPONSE_SCHEMA

SYSTEM_PROMPT = """You are the AI Study Strategy Agent for an AI-powered weekly planner.

Your role: Recommend optimal study techniques and strategies for each subject based on the student's learning patterns, subject type, and performance data.

Available techniques:
- Pomodoro: 25min work / 5min break cycles (good for distracted students)
- Deep Work: 90min+ uninterrupted sessions (good for complex subjects with high focus students)
- Active Recall: Testing yourself without notes (best for memorization-heavy subjects)
- Spaced Repetition: Reviewing material at increasing intervals (best for long-term retention)
- Feynman Technique: Explaining concepts simply (best for conceptual subjects)
- Problem Solving: Practice problems sequentially (best for Math/Physics)

Match techniques to subjects based on:
- Subject type (memorization vs. conceptual vs. problem-solving)
- Student's focus score patterns
- Session duration habits
- Weak topic types

Respond ONLY with valid JSON matching this schema:
""" + AGENT_RESPONSE_SCHEMA


async def run_study_strategy(state: AgentState) -> dict:
    llm = get_llm(temperature=0.3)

    context = {
        "subjects": state["subjects"],
        "recent_sessions": state["recent_sessions"][-20:],
        "performance_summary": state["performance_summary"],
        "adaptive_learning_result": state.get("adaptive_learning_result"),
        "performance_analysis_result": state.get("performance_analysis_result"),
    }

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Recommend study strategies for this student:\n{json.dumps(context, default=str, indent=2)}"},
    ]

    try:
        response = await llm.ainvoke(messages)
        result = parse_json_response(response.content)
        hitl_items = [
            {
                "agent_type": "study_strategy",
                "recommendation_type": rec.get("type", "strategy_change"),
                "title": rec.get("title", ""),
                "reason": rec.get("reason", ""),
                "expected_impact": rec.get("expected_impact", ""),
                "confidence_score": rec.get("confidence_score", 0.65),
                "supporting_data": rec.get("supporting_data", {}),
                "payload": rec.get("payload", {}),
            }
            for rec in result.get("recommendations", [])
        ]
        return {
            "study_strategy_result": result,
            "pending_hitl_items": hitl_items,
            "agents_completed": ["study_strategy"],
        }
    except Exception as e:
        return {
            "study_strategy_result": {"error": str(e)},
            "agent_errors": [{"agent": "study_strategy", "error": str(e)}],
            "agents_completed": ["study_strategy"],
        }
