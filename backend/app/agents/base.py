import json
from langchain_google_genai import ChatGoogleGenerativeAI
from app.config import get_settings

settings = get_settings()


def get_llm(temperature: float = 0.3) -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model="gemini-3.1-flash-lite-preview",
        google_api_key=settings.google_api_key,
        temperature=temperature,
    )


def parse_json_response(text: str) -> dict:
    """Extract JSON from LLM response, stripping markdown fences if present."""
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        lines = [l for l in lines if not l.startswith("```")]
        text = "\n".join(lines)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"recommendations": [], "analysis_summary": text, "agent_notes": "JSON parse failed"}


AGENT_RESPONSE_SCHEMA = """
{
  "recommendations": [
    {
      "type": "<recommendation_type>",
      "title": "<short human-readable title>",
      "reason": "<detailed reason with data references>",
      "expected_impact": "<what will improve and by how much>",
      "confidence_score": 0.0,
      "supporting_data": {},
      "payload": {}
    }
  ],
  "analysis_summary": "<overall summary of findings>",
  "agent_notes": "<any caveats or data quality notes>"
}
"""
