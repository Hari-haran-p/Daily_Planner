import json
from app.agents.state import AgentState
from app.agents.base import get_llm, parse_json_response

EXAM_PROMPT = """You are the Exam Generation Agent for an AI-powered weekly planner.

Your role: Generate adaptive practice exam questions based on syllabus topics, focusing on the student's weak areas. Adjust difficulty based on recent performance.

Generate a practice exam as JSON:
{
  "title": "<exam title>",
  "subject": "<subject name>",
  "difficulty_level": <1-5>,
  "total_marks": <number>,
  "questions": [
    {
      "id": 1,
      "question": "<question text>",
      "type": "mcq|short_answer|long_answer",
      "options": ["A", "B", "C", "D"],
      "correct_answer": "<answer>",
      "marks": <number>,
      "topic": "<topic name>",
      "explanation": "<why this is the answer>"
    }
  ],
  "recommendations": [],
  "analysis_summary": "<rationale for question selection>",
  "agent_notes": ""
}
"""


FALLBACK_QUESTIONS: dict[str, list[dict]] = {
    "Physics": [
        {"id": 1, "question": "State Newton's second law of motion and write its mathematical form.", "type": "short_answer", "correct_answer": "F = ma", "marks": 2, "topic": "Laws of Motion", "explanation": "Force equals mass times acceleration."},
        {"id": 2, "question": "Which of the following is a scalar quantity?", "type": "mcq", "options": ["Velocity", "Force", "Speed", "Displacement"], "correct_answer": "Speed", "marks": 1, "topic": "Units & Measurement", "explanation": "Speed has magnitude only, no direction."},
        {"id": 3, "question": "Define electric potential difference and state its SI unit.", "type": "short_answer", "correct_answer": "Work done per unit charge; Volt (V)", "marks": 2, "topic": "Electrostatics", "explanation": "V = W/Q"},
        {"id": 4, "question": "A body moves with uniform velocity. What is its acceleration?", "type": "mcq", "options": ["Positive", "Negative", "Zero", "Infinite"], "correct_answer": "Zero", "marks": 1, "topic": "Kinematics", "explanation": "Uniform velocity means no change in velocity, so acceleration = 0."},
        {"id": 5, "question": "Explain the principle of superposition of waves.", "type": "long_answer", "correct_answer": "When two or more waves overlap, resultant displacement equals the algebraic sum of individual displacements.", "marks": 3, "topic": "Waves", "explanation": "Fundamental principle of wave behaviour."},
    ],
    "Maths": [
        {"id": 1, "question": "Differentiate f(x) = x³ + 2x² − 5x + 3 with respect to x.", "type": "short_answer", "correct_answer": "3x² + 4x − 5", "marks": 2, "topic": "Differentiation", "explanation": "Power rule: d/dx(xⁿ) = nxⁿ⁻¹"},
        {"id": 2, "question": "What is the value of sin(90°)?", "type": "mcq", "options": ["0", "1", "−1", "√2/2"], "correct_answer": "1", "marks": 1, "topic": "Trigonometry", "explanation": "sin(90°) = 1 by definition."},
        {"id": 3, "question": "Find the determinant of the matrix [[2, 3], [1, 4]].", "type": "short_answer", "correct_answer": "5", "marks": 2, "topic": "Matrices", "explanation": "det = (2×4) − (3×1) = 8 − 3 = 5"},
        {"id": 4, "question": "Evaluate ∫(2x + 1)dx.", "type": "short_answer", "correct_answer": "x² + x + C", "marks": 2, "topic": "Integration", "explanation": "Integrate term by term."},
        {"id": 5, "question": "Which conic section is represented by x² + y² = 25?", "type": "mcq", "options": ["Parabola", "Ellipse", "Circle", "Hyperbola"], "correct_answer": "Circle", "marks": 1, "topic": "Conic Sections", "explanation": "Equal coefficients and same sign → circle, radius = 5."},
    ],
    "Chemistry": [
        {"id": 1, "question": "State the Aufbau principle.", "type": "short_answer", "correct_answer": "Electrons fill orbitals in order of increasing energy.", "marks": 2, "topic": "Atomic Structure", "explanation": "Lowest energy orbitals fill first."},
        {"id": 2, "question": "What is the hybridization of carbon in methane (CH₄)?", "type": "mcq", "options": ["sp", "sp²", "sp³", "sp³d"], "correct_answer": "sp³", "marks": 1, "topic": "Chemical Bonding", "explanation": "4 bond pairs → tetrahedral → sp³ hybridization."},
        {"id": 3, "question": "Define molar mass and calculate the molar mass of H₂O.", "type": "short_answer", "correct_answer": "Mass of 1 mole of substance; 18 g/mol", "marks": 2, "topic": "Mole Concept", "explanation": "H: 2×1 + O: 16 = 18 g/mol"},
        {"id": 4, "question": "Which among the following is an exothermic reaction?", "type": "mcq", "options": ["Photosynthesis", "Combustion", "Electrolysis", "Rusting prevention"], "correct_answer": "Combustion", "marks": 1, "topic": "Thermochemistry", "explanation": "Combustion releases heat to surroundings."},
        {"id": 5, "question": "Explain Le Chatelier's principle with an example.", "type": "long_answer", "correct_answer": "If a system at equilibrium is disturbed, it shifts to counteract the disturbance. E.g., increasing pressure in N₂+3H₂⇌2NH₃ shifts equilibrium towards NH₃.", "marks": 3, "topic": "Chemical Equilibrium", "explanation": "Equilibrium shift principle."},
    ],
    "Computer Science": [
        {"id": 1, "question": "What is the time complexity of binary search?", "type": "mcq", "options": ["O(n)", "O(n²)", "O(log n)", "O(n log n)"], "correct_answer": "O(log n)", "marks": 1, "topic": "Algorithms", "explanation": "Binary search halves the search space each step."},
        {"id": 2, "question": "Define a stack and state its two primary operations.", "type": "short_answer", "correct_answer": "LIFO data structure; push (insert) and pop (remove).", "marks": 2, "topic": "Data Structures", "explanation": "Stack follows Last In First Out principle."},
        {"id": 3, "question": "Write the truth table for the AND gate.", "type": "short_answer", "correct_answer": "0·0=0, 0·1=0, 1·0=0, 1·1=1", "marks": 2, "topic": "Boolean Algebra", "explanation": "AND outputs 1 only when both inputs are 1."},
        {"id": 4, "question": "Which protocol is used to assign IP addresses dynamically?", "type": "mcq", "options": ["FTP", "HTTP", "DHCP", "SMTP"], "correct_answer": "DHCP", "marks": 1, "topic": "Networking", "explanation": "DHCP = Dynamic Host Configuration Protocol."},
        {"id": 5, "question": "Explain the difference between primary and secondary memory.", "type": "long_answer", "correct_answer": "Primary memory (RAM/ROM) is directly accessed by CPU, volatile/non-volatile. Secondary memory (HDD/SSD) stores data permanently but is slower.", "marks": 3, "topic": "Computer Organisation", "explanation": "Hierarchy of memory systems."},
    ],
}


def _fallback_exam(subject_name: str, difficulty: int, num_questions: int) -> dict:
    """Return pre-written questions when LLM is unavailable."""
    bank = FALLBACK_QUESTIONS.get(subject_name, FALLBACK_QUESTIONS["Physics"])
    questions = (bank * ((num_questions // len(bank)) + 1))[:num_questions]
    for i, q in enumerate(questions, 1):
        q = dict(q)
        q["id"] = i
        questions[i - 1] = q
    total = sum(q.get("marks", 1) for q in questions)
    return {
        "title": f"{subject_name} Practice Exam",
        "subject": subject_name,
        "difficulty_level": difficulty,
        "total_marks": total,
        "questions": questions,
        "analysis_summary": "Auto-generated from question bank (LLM unavailable).",
        "agent_notes": "fallback",
    }


async def generate_exam(
    subject_name: str,
    topics: list[str],
    weak_topics: list[str],
    difficulty: int = 3,
    num_questions: int = 10,
) -> dict:
    try:
        llm = get_llm(temperature=0.5)
        context = {
            "subject": subject_name,
            "available_topics": topics,
            "weak_topics": weak_topics,
            "difficulty_level": difficulty,
            "num_questions": num_questions,
            "instructions": "Focus 60% of questions on weak_topics. Mix MCQ (60%), short answer (30%), long answer (10%).",
        }
        messages = [
            {"role": "system", "content": EXAM_PROMPT},
            {"role": "user", "content": f"Generate a practice exam:\n{json.dumps(context, indent=2)}"},
        ]
        response = await llm.ainvoke(messages)
        result = parse_json_response(response.content)
        if result.get("questions"):
            return result
    except Exception:
        pass
    return _fallback_exam(subject_name, difficulty, num_questions)


async def run_exam_generator(state: AgentState) -> dict:
    llm = get_llm(temperature=0.4)

    context = {
        "subjects": state["subjects"],
        "recent_exam_results": state["recent_exam_results"],
        "syllabus_coverage": state["syllabus_coverage"],
        "performance_summary": state["performance_summary"],
    }

    messages = [
        {"role": "system", "content": EXAM_PROMPT},
        {"role": "user", "content": f"Recommend what exams to schedule next:\n{json.dumps(context, default=str, indent=2)}"},
    ]

    try:
        response = await llm.ainvoke(messages)
        result = parse_json_response(response.content)
        hitl_items = [
            {
                "agent_type": "exam_generator",
                "recommendation_type": "exam_schedule",
                "title": f"Practice exam recommended",
                "reason": result.get("analysis_summary", ""),
                "expected_impact": "Identifies weak areas and improves retention",
                "confidence_score": 0.75,
                "supporting_data": {"subjects": [s.get("name") for s in state["subjects"]]},
                "payload": {"action": "schedule_exam", "exam_data": result},
            }
        ] if result.get("questions") else []

        return {
            "exam_generation_result": result,
            "pending_hitl_items": hitl_items,
            "agents_completed": ["exam_generator"],
        }
    except Exception as e:
        return {
            "exam_generation_result": {"error": str(e)},
            "agent_errors": [{"agent": "exam_generator", "error": str(e)}],
            "agents_completed": ["exam_generator"],
        }
