"""Planning node for the Universal Agent with LangGraph."""

import asyncio
import os
from typing import Dict, Any, List
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from src.states.agent_state import AgentState
from src.utils.logger import get_logger

logger = get_logger(__name__)

# Initialize LLM with configurable base URL
api_base = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
llm = ChatOpenAI(
    model=os.getenv("OPENAI_MODEL", "gpt-4-turbo-preview"),
    temperature=0.1,
    base_url=api_base,
)


async def create_plan(state: AgentState) -> Dict[str, Any]:
    """Create a plan for complex tasks that require multiple steps."""
    logger.info("planning: start")

    # Get the current task and any existing messages
    current_task = state.current_task
    messages = state.messages
    tool_results = state.tool_results
    memory_context = (state.context or {}).get("memory_context", "")
    logger.info(
        "planning: current_task='%s' messages=%d tool_results=%d",
        current_task,
        len(messages) if messages else 0,
        len(tool_results) if tool_results else 0,
    )

    # Format recent tool results for context
    recent_results = ""
    if tool_results:
        recent_results = "\nRecent tool results:\n"
        for i, result in enumerate(tool_results[-3:]):  # Last 3 results
            tool_name = result.get("tool", "unknown")
            result_data = str(result.get("result", ""))[:500]  # Truncate long results
            recent_results += f"Step {i + 1}: {tool_name} -> {result_data}...\n"

    # Create system prompt for planning
    system_prompt = f"""
    You are a planning expert for the Universal Agent. A user has requested: "{current_task}"

    Reusable memory context:
    {memory_context or '(none)'}
    
    Previous conversation and tool results:
    {recent_results}
    
    Create a step-by-step plan to fulfill this request. Consider:
    1. What information do we need?
    2. What tools should we use?
    3. What order should the steps be performed?
    4. What are potential challenges?
    
    Return a structured plan with clear steps and estimated complexity.
    """

    try:
        # Create messages for the LLM
        planning_messages = [SystemMessage(content=system_prompt)]

        # Add recent messages if available
        if messages:
            # Add the latest user message
            last_user_message = None
            for msg in reversed(messages):
                if hasattr(msg, "content") and hasattr(msg, "role"):
                    if msg.role == "user":
                        last_user_message = msg
                        break
                    elif msg.role == "assistant":
                        planning_messages.insert(1, msg)
                        break

            if last_user_message:
                planning_messages.append(
                    HumanMessage(content=last_user_message.content)
                )

        # Call the LLM to create a plan
        response = await llm.ainvoke(planning_messages)

        # Parse the response to extract plan and complexity
        plan_text = response.content

        # Determine plan complexity based on the plan
        if len(plan_text.split()) > 100:  # Rough metric
            complexity = "complex"
        elif len(plan_text.split()) > 50:
            complexity = "moderate"
        else:
            complexity = "simple"

        # Determine if it's an iterative plan
        if any(
            keyword in plan_text.lower()
            for keyword in ["iterate", "repeat", "loop", "until"]
        ):
            complexity = "iterative"

        thoughts = [f"Created a {complexity} plan based on the request"]
        logger.info("planning: complete complexity=%s", complexity)

        return {
            "plan": [
                plan_text
            ],  # In a real implementation, this would be a structured plan
            "plan_complexity": complexity,
            "thoughts": thoughts,
            "current_task": current_task,
        }

    except Exception as e:
        logger.exception("planning: failed")
        return {
            "plan": ["Error occurred during planning"],
            "plan_complexity": "simple",  # Default to simple on error
            "thoughts": [f"Error in planning: {str(e)}"],
            "current_task": current_task,
        }
