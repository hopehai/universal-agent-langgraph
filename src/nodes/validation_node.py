"""Validation node for the Universal Agent with LangGraph."""

import asyncio
import os
from typing import Dict, Any
from src.states.agent_state import AgentState
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from src.utils.logger import get_logger

logger = get_logger(__name__)

# Initialize LLM with configurable base URL
api_base = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
llm = ChatOpenAI(
    model=os.getenv("OPENAI_MODEL", "gpt-4-turbo-preview"),
    temperature=0.1,
    base_url=api_base,
)


async def validate_output(state: AgentState) -> Dict[str, Any]:
    """Validate the output from the tool execution."""
    logger.info("validation: start")

    tool_results = state.tool_results
    current_task = state.current_task
    final_response = state.final_response
    memory_context = (state.context or {}).get("memory_context", "")
    logger.info(
        "validation: task='%s' tool_results=%d final_response_len=%d",
        current_task,
        len(tool_results) if tool_results else 0,
        len(final_response) if final_response else 0,
    )

    # Format results for validation
    results_text = ""
    for i, result in enumerate(tool_results):
        tool_name = result.get("tool", "unknown")
        result_data = result.get("result", "")
        results_text += (
            f"Step {i + 1} - Tool: {tool_name}\nResult: {str(result_data)[:500]}...\n"
        )

    validation_prompt = f"""
    You are a validation expert. Review the following results to determine if they adequately fulfill the user's request.

    Reusable memory context:
    {memory_context or '(none)'}
    
    User's request: {current_task}
    
    Tool execution results:
    {results_text}
    
    Final response prepared: {final_response}
    
    Assess:
    1. Are the results complete and accurate?
    2. Does the response adequately address the user's needs?
    3. Are there any obvious errors or omissions?
    
    Respond with either:
    - "valid" if the results are acceptable
    - "invalid" if there are significant issues that need correction
    - "uncertain" if you cannot determine validity without human input
    """

    try:
        validation_messages = [
            SystemMessage(content=validation_prompt),
            HumanMessage(content=f"Validate these results for: {current_task}"),
        ]

        response = await llm.ainvoke(validation_messages)
        validation_result = response.content.strip().lower()

        # Normalize the result to expected values
        if "valid" in validation_result:
            validation_result = "valid"
        elif "invalid" in validation_result:
            validation_result = "invalid"
        elif "uncertain" in validation_result:
            validation_result = "uncertain"
        else:
            # Default to valid if LLM gave a different response
            validation_result = "valid"

        thoughts = [f"Validation result: {validation_result}"]
        logger.info("validation: result=%s", validation_result)

        return {"validation_result": validation_result, "thoughts": thoughts}

    except Exception as e:
        logger.exception("validation: failed")
        return {
            "validation_result": "uncertain",  # Default to uncertain on error
            "thoughts": [f"Error during validation: {str(e)}"],
        }
