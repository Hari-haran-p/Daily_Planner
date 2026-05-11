import operator
from typing import TypedDict, Annotated, Sequence, Optional
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    # Identity & routing
    user_id: str
    run_id: str
    triggered_by: str
    trigger_event: Optional[str]

    # Conversation messages
    messages: Annotated[Sequence[BaseMessage], add_messages]

    # Context snapshots loaded at graph start
    user_config: dict
    subjects: list
    current_schedule: dict
    recent_sessions: list
    performance_summary: dict
    syllabus_coverage: dict
    pending_recommendations: list
    recent_exam_results: list

    # Routing control
    agents_to_run: list
    agents_completed: Annotated[list, operator.add]
    current_agent: Optional[str]

    # Per-agent outputs
    schedule_optimization_result: Optional[dict]
    performance_analysis_result: Optional[dict]
    curriculum_result: Optional[dict]
    weather_leave_result: Optional[dict]
    exam_generation_result: Optional[dict]
    performance_prediction_result: Optional[dict]
    adaptive_learning_result: Optional[dict]
    study_strategy_result: Optional[dict]

    # HITL pending approvals collected across all agents
    pending_hitl_items: Annotated[list, operator.add]

    # Error tracking
    agent_errors: Annotated[list, operator.add]

    # Metadata
    iteration_count: int
    max_iterations: int
    websocket_channel: Optional[str]
