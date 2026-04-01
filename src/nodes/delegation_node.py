"""Delegation node for the Universal Agent with LangGraph."""

import asyncio
from typing import Dict, Any
from src.states.agent_state import AgentState
from src.sub_agents import CodeSubAgent, FileSubAgent, WebSubAgent, TaskSubAgent
from src.sub_agents.communication import communicator
from src.utils.logger import get_logger

logger = get_logger(__name__)


def _state_value(state: object, key: str, default: Any = None) -> Any:
    """Read a state field from either AgentState or dict-like payloads."""
    if isinstance(state, dict):
        return state.get(key, default)
    return getattr(state, key, default)


async def delegate_to_subagent(state: AgentState) -> Dict[str, Any]:
    """Delegate the task to the appropriate sub-agent, with skill enhancement support."""
    logger.info("delegation: start")

    # Communicator processes any queued messages first
    communicator.process_incoming_messages()

    # Check if this is a skill execution task
    skill_results = _state_value(state, "skill_results", [])
    if skill_results:
        logger.info("delegation: returning skill results count=%d", len(skill_results))
        # If skills were executed, return their results
        return {
            "tool_results": [
                {"subagent": "skill_executor", "skill_results": skill_results}
            ],
            "thoughts": [f"Processed {len(skill_results)} skill results"],
            "execution_status": "complete",
        }

    category = _state_value(state, "category", "general")
    current_task = _state_value(state, "current_task", "")
    logger.info("delegation: category=%s task='%s'", category, current_task)

    # Initialize sub-agents
    sub_agents = {
        "code": CodeSubAgent(),
        "file": FileSubAgent(),
        "web": WebSubAgent(),
        "task": TaskSubAgent(),
    }

    # Ensure all agents are registered with the communicator
    for agent_name, agent_instance in sub_agents.items():
        communicator.register_agent(agent_name, agent_instance)

    try:
        # Get the appropriate sub-agent
        sub_agent = sub_agents.get(category)

        if not sub_agent:
            logger.info("delegation: no sub-agent for category=%s", category)
            # If no matching sub-agent, use general processing
            return {
                "tool_results": [
                    {
                        "subagent": "general",
                        "task": current_task,
                        "result": "Task processed by general handler",
                    }
                ],
                "thoughts": [
                    f"No specific sub-agent for category {category}, using general processing"
                ],
                "execution_status": "complete",
            }

        # Execute the task using the appropriate sub-agent
        # Pass in the context which might include results from other agents
        result = await sub_agent.execute_task(current_task, context=state.context)
        logger.info(
            "delegation: sub-agent=%s finished status=%s",
            category,
            result.get("status", "unknown"),
        )

        # Process any messages from inter-agent communication
        communicator.process_incoming_messages()

        # Format the result for the state
        formatted_result = {
            "subagent": category,
            "task": current_task,
            "status": result.get("status", "completed"),
            "result_summary": result.get("summary", "Task completed"),
            "details": result.get("results", []),
        }

        thoughts = [
            f"Delegated task to {category} sub-agent",
            f"Execution status: {result.get('status', 'unknown')}",
        ]

        return {
            "tool_results": [formatted_result],
            "thoughts": thoughts,
            "execution_status": result.get("status", "complete"),
        }

    except Exception as e:
        logger.exception("delegation: error while executing category=%s", category)
        return {
            "tool_results": [
                {
                    "subagent": category,
                    "task": current_task,
                    "error": f"Error in sub-agent execution: {str(e)}",
                }
            ],
            "thoughts": [f"Error delegating to {category} sub-agent: {str(e)}"],
            "execution_status": "error",
        }
