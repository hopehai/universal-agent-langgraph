import asyncio
import os
import sys
import uuid
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.markdown import Markdown

from langgraph.graph import StateGraph
from langchain_core.messages import HumanMessage

from states.agent_state import AgentState
from nodes.router_node import route_message
from nodes.planning_node import create_plan
from nodes.delegation_node import delegate_to_subagent
from nodes.tool_node import tool_executor
from nodes.response_node import generate_response
from nodes.human_feedback_node import human_in_the_loop
from nodes.validation_node import validate_output
from nodes.memory_node import update_memory

try:
    from src.utils.logger import get_logger, setup_logging, set_request_id
except ImportError:
    from utils.logger import get_logger, setup_logging, set_request_id

console = Console()
setup_logging()
logger = get_logger(__name__)


def _state_value(state: object, key: str, default: str) -> str:
    """Read a state field from either AgentState or dict-like payloads."""
    if isinstance(state, dict):
        return state.get(key, default)
    return getattr(state, key, default)


def create_graph():
    """Create the complex Universal Agent graph with sub-agent delegation."""
    logger.info("create_graph: start")

    # Create the graph
    workflow = StateGraph(AgentState)

    # Add all nodes
    workflow.add_node("router", route_message)
    workflow.add_node("planner", create_plan)
    workflow.add_node(
        "delegation", delegate_to_subagent
    )  # Replaces simple tool executor
    workflow.add_node("tool_execution", tool_executor)
    workflow.add_node("validation", validate_output)
    workflow.add_node("response_gen", generate_response)
    workflow.add_node("human_feedback", human_in_the_loop)
    workflow.add_node("memory_update", update_memory)

    # Add conditional edges from router based on task category instead of simple/complex
    workflow.add_conditional_edges(
        "router",
        lambda x: _state_value(x, "category", "general"),
        {
            "code": "delegation",
            "file": "delegation",
            "web": "delegation",
            "task": "delegation",
            "general": "delegation",
            "skill": "delegation",
        },
    )

    # Delegation can either go directly to validation or back to planner if more steps needed
    workflow.add_conditional_edges(
        "delegation",
        lambda x: _state_value(x, "execution_status", "complete"),
        {
            "complete": "validation",
            "partial": "planner",  # Need to plan more steps
            "error": "planner",  # Need to replan due to errors
            "requires_confirmation": "human_feedback",
        },
    )

    # Planner can route back to delegation for complex plans
    workflow.add_conditional_edges(
        "planner",
        lambda x: _state_value(x, "plan_complexity", "simple"),
        {"simple": "delegation", "complex": "delegation", "iterative": "delegation"},
    )

    # Tool execution can either validate or return to planner if more steps needed
    workflow.add_conditional_edges(
        "tool_execution",
        lambda x: _state_value(x, "execution_status", "complete"),
        {
            "complete": "validation",
            "partial": "planner",  # Need to plan more steps
            "error": "planner",  # Need to replan due to errors
            "requires_confirmation": "human_feedback",
        },
    )

    # Validation can either return to tool execution/delegation if issues found, or proceed to response
    workflow.add_conditional_edges(
        "validation",
        lambda x: _state_value(x, "validation_result", "valid"),
        {
            "valid": "response_gen",
            "invalid": "planner",  # Need to fix the output
            "uncertain": "human_feedback",  # Need human judgment
        },
    )

    # Human feedback node can either go back to planner or to response generation
    workflow.add_conditional_edges(
        "human_feedback",
        lambda x: _state_value(x, "feedback_action", "proceed"),
        {
            "proceed": "response_gen",
            "revise": "planner",
            "elaborate": "delegation",  # Go back to sub-agents for more details
        },
    )

    # Response generation can either complete or loop back for more iterations
    workflow.add_conditional_edges(
        "response_gen",
        lambda x: _state_value(x, "response_status", "complete"),
        {
            "complete": "memory_update",
            "follow_up_needed": "router",  # Go back to router for follow-up
            "clarification_needed": "human_feedback",
        },
    )

    # Memory update connects back to start for continued interaction
    workflow.add_edge("memory_update", "__end__")

    # Set entry point
    workflow.set_entry_point("router")

    # Compile the graph
    compiled = workflow.compile()
    logger.info("create_graph: compiled successfully")
    return compiled


async def run_interactive_session(app):
    """Run the interactive session with the user."""
    logger.info("interactive_session: started")
    console.print(
        Panel(
            "[bold green]Universal Agent with LangGraph Initialized![/bold green]",
            title="Welcome",
        )
    )
    console.print("[yellow]Type 'quit' to exit, 'help' for commands.[/yellow]\n")

    # Initial state setup
    initial_state = {
        "messages": [],
        "current_task": "",
        "plan": [],
        "tool_results": [],
        "session_id": f"session_{int(asyncio.get_event_loop().time())}",
        "thoughts": [],
        "active_tools": [],
        "final_response": "",
        "task_completed": False,
        "context": {},
        "task_type": "unknown",
        "plan_complexity": "simple",
        "execution_status": "initial",
        "validation_result": "pending",
        "response_status": "initial",
        "feedback_action": "proceed",
        "category": "general",
        "skill_results": [],
    }

    state = initial_state
    set_request_id("session-init")
    logger.info("interactive_session: initialized session_id=%s", state["session_id"])

    while True:
        try:
            user_input = Prompt.ask("[bold blue]Enter your request[/bold blue]")
            request_id = uuid.uuid4().hex[:8]
            set_request_id(request_id)
            logger.info("interactive_session: request_id assigned=%s", request_id)
            logger.info("interactive_session: user_input=%s", user_input)

            if user_input.lower() in ["quit", "exit", "q"]:
                logger.info("interactive_session: received exit command")
                break

            if user_input.lower() == "help":
                logger.info("interactive_session: showing help")
                show_help()
                continue

            # Add user message to state
            user_message = HumanMessage(content=user_input)
            state["messages"].append(user_message)
            state["current_task"] = user_input

            # Run the graph for this user input
            logger.info("interactive_session: invoking graph")
            result = await app.ainvoke(state)
            logger.info(
                "interactive_session: graph completed category=%s execution_status=%s response_status=%s",
                result.get("category"),
                result.get("execution_status"),
                result.get("response_status"),
            )

            # Update state with latest results
            state.update(result)

            # Display the response
            response = result.get("final_response", "No response generated")
            console.print("\n[cyan]Agent Response:[/cyan]\n")
            console.print(Markdown(response))

            console.print("\n" + "=" * 80 + "\n")

        except KeyboardInterrupt:
            logger.info("interactive_session: interrupted by keyboard")
            break
        except Exception as e:
            logger.exception("interactive_session: error while processing request")
            console.print(f"\n[red]Error processing request:[/red] {str(e)}")
            import traceback

            traceback.print_exc()


def main():
    """Main entry point for the Universal Agent with LangGraph."""
    logger.info("main: startup")
    # Load environment variables
    load_dotenv()

    # Check if OpenAI API key is available
    if not os.getenv("OPENAI_API_KEY"):
        logger.error("main: OPENAI_API_KEY is missing")
        console.print(
            "[red]Error: OPENAI_API_KEY environment variable is required.[/red]"
        )
        console.print("Please create a .env file with your OpenAI API key.")
        sys.exit(1)

    console.print("[green]Initializing Universal Agent with LangGraph...[/green]")

    # Create the complex graph with sub-agent support
    logger.info("main: creating graph")
    app = create_graph()

    # Start the interactive session
    try:
        asyncio.run(run_interactive_session(app))
    except KeyboardInterrupt:
        logger.info("main: shutdown by keyboard interrupt")
        console.print("\n[yellow]Goodbye![/yellow]")
        sys.exit(0)


def show_help():
    """Show available commands and usage."""
    help_text = """
    [bold]Available Commands:[/bold]
    
    • Help commands:
      - 'help' - Show this help message
      - 'quit' or 'q' - Exit the agent
    
    [bold]Capabilities:[/bold]
    
    • Code Assistance:
      - Generate and modify Python code
      - Analyze existing code structures
      - Create function stubs and tests
    
    • File Operations:
      - Read, write, and modify files
      - List directories
      - Search for files by pattern
    
    • Web Services:
      - Search the web for information
      - Fetch content from URLs
      - Retrieve web page content
    
    • Task Management:
      - Create and manage tasks
      - Track progress on assignments
    
    [bold]Skills:[/bold]
    
    • Skills Framework:
      - Skills are defined in .md files in the skills/ directory
      - Skills can trigger sub-agents, commands, or file operations
      - Skills are matched based on trigger patterns in user input
    """
    console.print(Panel(help_text, title="Help"))


if __name__ == "__main__":
    main()
