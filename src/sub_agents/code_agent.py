"""Code Sub-Agent for the Universal Agent with LangGraph."""

from typing import Dict, Any, List
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
import asyncio
import re

from src.tools import analyze_python_code, extract_imports, format_python_code
from .communication import communicator, Message, MessageType
from src.utils.logger import get_logger

logger = get_logger(__name__)


class CodeSubAgent:
    def __init__(self):
        self.llm = ChatOpenAI(model="gpt-4-turbo-preview")
        self.available_tools = [
            analyze_python_code,
            extract_imports,
            format_python_code,
        ]
        self.agent_name = "code_agent"

        # Register with the communicator
        communicator.register_agent(self.agent_name, self)

    async def execute_task(
        self, task: str, context: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """Execute code-related tasks."""
        logger.info("code_agent: execute_task start task='%s'", task)
        # First check if we need information from other agents
        enhanced_context = await self._gather_context_from_other_agents(task, context)

        system_prompt = f"""
        You are a code specialist. The user has requested: "{task}"
        
        Additional context from other agents: {enhanced_context}
        
        Available code tools:
        - analyze_python_code: Analyze Python code in a file
        - extract_imports: Extract import statements from a Python file  
        - format_python_code: Format Python code using black
        
        Use the appropriate tools to fulfill the user's request.
        """

        messages = [SystemMessage(content=system_prompt), HumanMessage(content=task)]

        # Identify relevant files from the task
        import re

        py_file_matches = re.findall(r'["\']([^"\']+\.(py|ipynb))["\']', task)
        if py_file_matches:
            logger.info("code_agent: detected python files count=%d", len(py_file_matches))
            results = []
            for match in py_file_matches:
                file_path = match[0]
                try:
                    # Perform analysis
                    analysis = analyze_python_code(file_path)
                    results.append({"file": file_path, "analysis": analysis})
                except Exception as e:
                    logger.exception("code_agent: analysis failed file=%s", file_path)
                    results.append({"file": file_path, "error": str(e)})

            return {
                "status": "completed",
                "results": results,
                "summary": f"Analyzed {len([r for r in results if 'error' not in r])} Python files",
            }
        else:
            logger.info("code_agent: general branch")
            # If no specific files mentioned, return a general response
            return {
                "status": "completed",
                "results": [{"task": task, "message": "Code task processed"}],
                "summary": "Processed general code task",
            }

    async def _gather_context_from_other_agents(
        self, task: str, context: Dict[str, Any] = None
    ) -> str:
        """Gather context from other agents if needed."""
        # Determine if we need additional context
        if any(
            kw in task.lower()
            for kw in [
                "dependencies",
                "imports",
                "other files",
                "project structure",
                "repo",
            ]
        ):
            try:
                # Ask the file agent for project structure
                file_context = await communicator.send_request_and_wait(
                    self.agent_name,
                    "file_agent",
                    {"request": "get_project_structure", "original_task": task},
                )

                if file_context and file_context.get("status") != "error":
                    return f"Project structure and files: {file_context}"
            except Exception as e:
                logger.exception("code_agent: context request failed")

        return "No additional context retrieved"

    def receive_message(self, message: Message) -> Dict[str, Any]:
        """Receive and process messages from other agents."""
        logger.info("code_agent: receive_message type=%s", message.message_type)
        if message.message_type == MessageType.REQUEST:
            request_type = message.content.get("request", "")

            if request_type == "analyze_code":
                file_path = message.content.get("file_path")
                if file_path:
                    try:
                        analysis = analyze_python_code(file_path)
                        return {
                            "status": "success",
                            "analysis": analysis,
                            "message": f"Analysis of {file_path} completed",
                        }
                    except Exception as e:
                        return {"status": "error", "error": str(e)}

            elif request_type == "get_imports":
                file_path = message.content.get("file_path")
                if file_path:
                    try:
                        imports = extract_imports(file_path)
                        return {
                            "status": "success",
                            "imports": imports,
                            "message": f"Import analysis of {file_path} completed",
                        }
                    except Exception as e:
                        return {"status": "error", "error": str(e)}

        return {"status": "received", "message": "Message processed"}
