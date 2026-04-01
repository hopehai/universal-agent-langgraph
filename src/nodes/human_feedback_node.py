"""Human feedback node for the Universal Agent with LangGraph."""

import asyncio
from typing import Dict, Any
from src.states.agent_state import AgentState
from rich.console import Console
from rich.prompt import Prompt
from src.utils.logger import get_logger

console = Console()
logger = get_logger(__name__)


async def human_in_the_loop(state: AgentState) -> Dict[str, Any]:
    """Handle points where human feedback is needed."""
    logger.info("human_feedback: start")

    # In a real implementation, this would interface with a UI or messaging system
    # For now, we'll simulate with console interaction

    current_task = state.current_task
    tool_results = state.tool_results
    final_response = state.final_response
    logger.info(
        "human_feedback: task='%s' tool_results=%d",
        current_task,
        len(tool_results) if tool_results else 0,
    )

    # Determine if we need confirmation or clarification
    needs_confirmation = any(
        "confirm" in str(result).lower() or "approval" in str(result).lower()
        for result in [r.get("result", "") for r in tool_results]
    )

    if needs_confirmation:
        logger.info("human_feedback: confirmation required")
        console.print(
            f"[yellow]The task '{current_task}' requires your confirmation.[/yellow]"
        )
        response = Prompt.ask("Do you want to proceed? (yes/no/modify)")

        if response.lower() in ["no", "n"]:
            logger.info("human_feedback: user declined")
            return {
                "feedback_action": "revise",
                "thoughts": ["User declined, returning to planner for revision"],
            }
        elif response.lower() in ["modify", "m"]:
            logger.info("human_feedback: user requested modify")
            new_task = Prompt.ask("Please provide modified instructions")
            return {
                "feedback_action": "revise",
                "current_task": new_task,
                "thoughts": ["User provided modified instructions"],
            }
        else:
            logger.info("human_feedback: user approved proceed")
            return {
                "feedback_action": "proceed",
                "thoughts": ["User confirmed, proceeding with execution"],
            }
    else:
        logger.info("human_feedback: review flow")
        # For this simulation, we'll assume the response needs review
        console.print("[yellow]Review needed for the following response:[/yellow]")
        console.print(f"[white]{final_response}[/white]")

        response = Prompt.ask("How should I proceed? (proceed/revise/elaborate)")

        if response.lower() in ["revise", "modify"]:
            logger.info("human_feedback: user selected revise")
            return {
                "feedback_action": "revise",
                "thoughts": ["User requested revision"],
            }
        elif response.lower() == "elaborate":
            logger.info("human_feedback: user selected elaborate")
            return {
                "feedback_action": "elaborate",
                "thoughts": ["User requested more details"],
            }
        else:
            logger.info("human_feedback: user selected proceed")
            return {
                "feedback_action": "proceed",
                "thoughts": ["User approved, proceeding"],
            }
