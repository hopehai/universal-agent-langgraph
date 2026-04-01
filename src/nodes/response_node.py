"""Response generation node for the Universal Agent with LangGraph."""

import asyncio
import os
from typing import Dict, Any
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from src.states.agent_state import AgentState
from src.utils.logger import get_logger

logger = get_logger(__name__)

# Initialize LLM with configurable base URL
api_base = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
llm = ChatOpenAI(
    model=os.getenv("OPENAI_MODEL", "gpt-4-turbo-preview"),
    temperature=float(os.getenv("OPENAI_TEMPERATURE", "0.7")),
    base_url=api_base,
)


async def generate_response(state: AgentState) -> Dict[str, Any]:
    """Generate the final response to the user based on tool execution results."""
    logger.info("response: start")

    # Get the original user request, tool results, and internal thoughts
    current_task = state.current_task
    tool_results = state.tool_results
    thoughts = state.thoughts
    memory_context = (state.context or {}).get("memory_context", "")
    logger.info(
        "response: task='%s' tool_results=%d thoughts=%d",
        current_task,
        len(tool_results) if tool_results else 0,
        len(thoughts) if thoughts else 0,
    )

    # Format tool results for the LLM
    formatted_results = ""
    for i, result in enumerate(tool_results):
        tool_name = result.get("tool", "unknown")
        result_data = result.get("result", "no result")

        formatted_results += f"\nStep {i + 1} - Tool Used: {tool_name}\n"
        if "params" in result:
            formatted_results += f"Parameters: {result['params']}\n"
        formatted_results += f"Result: {str(result_data)[:1000]}{'...' if len(str(result_data)) > 1000 else ''}\n"

    if not formatted_results:
        formatted_results = "No specific tools were needed for this request."

    # Create system message with context
    system_message = f"""
    You are a helpful Universal Agent. A user made a request and your system has analyzed it and executed appropriate tools.

    Reusable memory context:
    {memory_context or '(none)'}
    
    Original request: {current_task}
    
    Tool execution results:
    {formatted_results}
    
    Internal thoughts during processing:
    {chr(10).join(thoughts)}
    
    Based on the original request and the tool execution results, please provide a comprehensive and helpful response to the user.
    Explain what you did and what the results mean in a clear, user-friendly way.
    If you couldn't fully satisfy the request, explain what was done and what limitations were encountered.
    """

    try:
        # Generate the final response
        response = await llm.ainvoke([SystemMessage(content=system_message)])
        logger.info("response: complete response_len=%d", len(response.content))

        return {"final_response": response.content, "response_status": "complete"}
    except Exception as e:
        logger.exception("response: failed")
        error_response = f"I apologize, but I encountered an error while processing your request: {str(e)}. Please try again."

        return {"final_response": error_response, "response_status": "error"}
