import uuid
import json
from datetime import datetime, timezone
from langgraph.graph import StateGraph, START, END
from langgraph.types import Send

from app.agents.state import AgentState
from app.agents.schedule_optimizer import run_schedule_optimizer
from app.agents.performance_analyzer import run_performance_analyzer
from app.agents.curriculum_agent import run_curriculum_agent
from app.agents.leave_agent import run_leave_agent
from app.agents.exam_generator import run_exam_generator
from app.agents.performance_predictor import run_performance_predictor
from app.agents.adaptive_learning import run_adaptive_learning
from app.agents.study_strategy import run_study_strategy
from app.agents.base import get_llm

COORDINATOR_PROMPT = """You are the Coordinator Agent for an AI-powered weekly planner.

Your role: Determine which specialized agents to invoke based on the trigger event and current context.

Available agents: schedule_optimizer, performance_analyzer, curriculum_agent, leave, exam_generator, performance_predictor, adaptive_learning, study_strategy

Routing rules:
- new_week → schedule_optimizer, performance_predictor, adaptive_learning, study_strategy
- pdf_uploaded → curriculum_agent, schedule_optimizer
- exam_logged → performance_analyzer, performance_predictor, study_strategy
- leave_check → leave, schedule_optimizer
- manual_analysis → performance_analyzer, performance_predictor
- scheduled_daily → performance_analyzer, adaptive_learning
- full_analysis → all agents

Return JSON: {"agents_to_run": ["agent1", "agent2"], "reasoning": "..."}
"""


async def coordinator_node(state: AgentState) -> dict:
    llm = get_llm(temperature=0.0)
    trigger = state.get("trigger_event", "new_week")

    routing_rules = {
        "new_week": ["schedule_optimizer", "performance_predictor", "adaptive_learning", "study_strategy"],
        "pdf_uploaded": ["curriculum_agent", "schedule_optimizer"],
        "exam_logged": ["performance_analyzer", "performance_predictor", "study_strategy"],
        "leave_check": ["leave", "schedule_optimizer"],
        "manual_analysis": ["performance_analyzer", "performance_predictor"],
        "scheduled_daily": ["performance_analyzer", "adaptive_learning"],
        "full_analysis": ["schedule_optimizer", "performance_analyzer", "curriculum_agent",
                          "leave", "exam_generator", "performance_predictor",
                          "adaptive_learning", "study_strategy"],
    }

    agents_to_run = routing_rules.get(trigger, routing_rules["new_week"])
    return {"agents_to_run": agents_to_run, "iteration_count": state.get("iteration_count", 0) + 1}


def route_to_agents(state: AgentState):
    """Fan-out: dispatch each required agent in parallel via Send."""
    agents = state.get("agents_to_run", [])
    sends = []
    agent_map = {
        "schedule_optimizer": "schedule_optimizer_node",
        "performance_analyzer": "performance_analyzer_node",
        "curriculum_agent": "curriculum_agent_node",
        "leave": "leave_node",
        "exam_generator": "exam_generator_node",
        "performance_predictor": "performance_predictor_node",
        "adaptive_learning": "adaptive_learning_node",
        "study_strategy": "study_strategy_node",
    }
    for agent in agents:
        if agent in agent_map:
            sends.append(Send(agent_map[agent], state))
    return sends if sends else END


async def aggregator_node(state: AgentState) -> dict:
    """Collect all agent outputs; dedup HITL items by title."""
    seen_titles = set()
    unique_hitl = []
    for item in state.get("pending_hitl_items", []):
        key = (item.get("agent_type"), item.get("title"))
        if key not in seen_titles:
            seen_titles.add(key)
            unique_hitl.append(item)
    return {"pending_hitl_items": unique_hitl}


async def persist_node(state: AgentState) -> dict:
    """Write recommendation_logs to DB and push WebSocket notification."""
    from app.database import AsyncSessionLocal
    from app.models.recommendation import RecommendationLog
    from app.services.websocket_manager import ws_manager

    hitl_items = state.get("pending_hitl_items", [])
    user_id = state["user_id"]
    run_id = state["run_id"]

    async with AsyncSessionLocal() as db:
        for item in hitl_items:
            rec = RecommendationLog(
                user_id=uuid.UUID(user_id),
                agent_type=item.get("agent_type", "coordinator"),
                recommendation_type=item.get("recommendation_type", "general"),
                title=item.get("title", ""),
                reason=item.get("reason", ""),
                expected_impact=item.get("expected_impact", ""),
                confidence_score=item.get("confidence_score", 0.5),
                supporting_data=item.get("supporting_data"),
                payload=item.get("payload"),
                coordinator_run_id=run_id,
                status="pending",
            )
            db.add(rec)
        await db.commit()

    if hitl_items:
        await ws_manager.send(user_id, {
            "type": "recommendations_ready",
            "payload": {
                "run_id": run_id,
                "count": len(hitl_items),
                "agents": list({i["agent_type"] for i in hitl_items}),
            },
        })

    return {}


def build_graph() -> StateGraph:
    graph = StateGraph(AgentState)

    graph.add_node("coordinator", coordinator_node)
    graph.add_node("schedule_optimizer_node", run_schedule_optimizer)
    graph.add_node("performance_analyzer_node", run_performance_analyzer)
    graph.add_node("curriculum_agent_node", run_curriculum_agent)
    graph.add_node("leave_node", run_leave_agent)
    graph.add_node("exam_generator_node", run_exam_generator)
    graph.add_node("performance_predictor_node", run_performance_predictor)
    graph.add_node("adaptive_learning_node", run_adaptive_learning)
    graph.add_node("study_strategy_node", run_study_strategy)
    graph.add_node("aggregator", aggregator_node)
    graph.add_node("persist", persist_node)

    graph.add_edge(START, "coordinator")
    graph.add_conditional_edges("coordinator", route_to_agents, [
        "schedule_optimizer_node", "performance_analyzer_node", "curriculum_agent_node",
        "leave_node", "exam_generator_node", "performance_predictor_node",
        "adaptive_learning_node", "study_strategy_node", END,
    ])

    for node in ["schedule_optimizer_node", "performance_analyzer_node", "curriculum_agent_node",
                 "leave_node", "exam_generator_node", "performance_predictor_node",
                 "adaptive_learning_node", "study_strategy_node"]:
        graph.add_edge(node, "aggregator")

    graph.add_edge("aggregator", "persist")
    graph.add_edge("persist", END)

    return graph.compile()


planner_graph = build_graph()


async def run_coordinator(
    user_id: str,
    trigger_event: str,
    context: dict,
) -> dict:
    run_id = str(uuid.uuid4())
    initial_state: AgentState = {
        "user_id": user_id,
        "run_id": run_id,
        "triggered_by": "api",
        "trigger_event": trigger_event,
        "messages": [],
        "user_config": context.get("user_config", {}),
        "subjects": context.get("subjects", []),
        "current_schedule": context.get("current_schedule", {}),
        "recent_sessions": context.get("recent_sessions", []),
        "performance_summary": context.get("performance_summary", {}),
        "syllabus_coverage": context.get("syllabus_coverage", {}),
        "pending_recommendations": context.get("pending_recommendations", []),
        "recent_exam_results": context.get("recent_exam_results", []),
        "agents_to_run": [],
        "agents_completed": [],
        "current_agent": None,
        "schedule_optimization_result": None,
        "performance_analysis_result": None,
        "curriculum_result": None,
        "weather_leave_result": None,
        "exam_generation_result": None,
        "performance_prediction_result": None,
        "adaptive_learning_result": None,
        "study_strategy_result": None,
        "pending_hitl_items": [],
        "agent_errors": [],
        "iteration_count": 0,
        "max_iterations": 3,
        "websocket_channel": user_id,
    }

    result = await planner_graph.ainvoke(initial_state)
    return {"run_id": run_id, "agents_run": result.get("agents_completed", []), "hitl_count": len(result.get("pending_hitl_items", []))}
