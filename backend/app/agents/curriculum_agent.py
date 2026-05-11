import json
from app.agents.state import AgentState
from app.agents.base import get_llm, parse_json_response, AGENT_RESPONSE_SCHEMA

SYLLABUS_PARSE_PROMPT = """You are the Curriculum Agent for an AI-powered weekly planner.

Your role: Parse raw syllabus text and extract a structured curriculum. Also analyze syllabus coverage and recommend topic focus areas based on completion status and upcoming exams.

When parsing a syllabus, output a JSON with this structure:
{
  "units": [
    {
      "name": "<unit name>",
      "weightage_percent": <number>,
      "chapters": [
        {
          "name": "<chapter name>",
          "topics": ["<topic1>", "<topic2>"],
          "estimated_hours": <number>,
          "completed": false,
          "completion_percent": 0
        }
      ]
    }
  ],
  "total_marks": <number>,
  "exam_pattern": {
    "mcq_count": <number>,
    "short_answer_count": <number>,
    "long_answer_count": <number>
  }
}

For recommendations, use the standard schema below.
""" + AGENT_RESPONSE_SCHEMA


async def run_curriculum_agent(state: AgentState) -> dict:
    llm = get_llm(temperature=0.1)

    context = {
        "subjects": state["subjects"],
        "syllabus_coverage": state["syllabus_coverage"],
        "performance_summary": state["performance_summary"],
    }

    messages = [
        {"role": "system", "content": SYLLABUS_PARSE_PROMPT},
        {"role": "user", "content": f"Analyze syllabus coverage and recommend focus areas:\n{json.dumps(context, default=str, indent=2)}"},
    ]

    try:
        response = await llm.ainvoke(messages)
        result = parse_json_response(response.content)
        hitl_items = [
            {
                "agent_type": "curriculum_agent",
                "recommendation_type": rec.get("type", "topic_focus"),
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
            "curriculum_result": result,
            "pending_hitl_items": hitl_items,
            "agents_completed": ["curriculum_agent"],
        }
    except Exception as e:
        return {
            "curriculum_result": {"error": str(e)},
            "agent_errors": [{"agent": "curriculum_agent", "error": str(e)}],
            "agents_completed": ["curriculum_agent"],
        }


async def parse_syllabus_text(raw_text: str, subject_name: str) -> dict:
    """Parse raw PDF text into structured syllabus. Used by upload endpoint."""
    llm = get_llm(temperature=0.0)
    messages = [
        {"role": "system", "content": SYLLABUS_PARSE_PROMPT},
        {"role": "user", "content": f"Parse this {subject_name} syllabus text into structured JSON:\n\n{raw_text[:8000]}"},
    ]
    response = await llm.ainvoke(messages)
    return parse_json_response(response.content)
