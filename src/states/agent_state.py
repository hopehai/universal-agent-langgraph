"""State definition for the Universal Agent with LangGraph."""

from typing import Annotated, List, Dict, Any, Optional, Union
from langgraph.graph import add_messages
from langchain_core.messages import BaseMessage
from pydantic import BaseModel, Field


class AgentState(BaseModel):
    """State for the Universal Agent."""

    # Messages in the conversation
    messages: Annotated[List[BaseMessage], add_messages]

    # Current task being worked on
    current_task: str = Field(default="", description="The current task from the user")

    # Plan for complex tasks
    plan: List[str] = Field(
        default_factory=list, description="Steps to accomplish the task"
    )

    # Results from tool executions
    tool_results: List[Dict[str, Any]] = Field(
        default_factory=list, description="Results from tool executions"
    )

    # Session identifier
    session_id: str = Field(default="", description="Current session identifier")

    # Agent's internal thoughts
    thoughts: List[str] = Field(
        default_factory=list, description="Internal reasoning steps"
    )

    # Active tools to use
    active_tools: List[str] = Field(
        default_factory=list, description="Tools currently available"
    )

    # Final response to the user
    final_response: str = Field(
        default="", description="Final response to return to the user"
    )

    # Whether the current task is completed
    task_completed: bool = Field(
        default=False, description="Whether the current task is completed"
    )

    # Additional context for the agent
    context: Dict[str, Any] = Field(
        default_factory=dict, description="Additional context for the task"
    )

    # Type of task (used for routing)
    task_type: str = Field(
        default="unknown", description="Type of task (simple, complex, needs_human)"
    )

    # Complexity of the plan
    plan_complexity: str = Field(
        default="simple", description="Complexity level of the plan"
    )

    # Status of execution
    execution_status: str = Field(
        default="initial", description="Current execution status"
    )

    # Result of validation
    validation_result: str = Field(
        default="pending", description="Result of output validation"
    )

    # Status of the response
    response_status: str = Field(
        default="initial", description="Status of the response generation"
    )

    # Action to take based on feedback
    feedback_action: str = Field(
        default="proceed", description="Action to take based on human feedback"
    )

    class Config:
        arbitrary_types_allowed = True
