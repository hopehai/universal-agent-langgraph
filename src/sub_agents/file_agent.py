"""File Sub-Agent for the Universal Agent with LangGraph."""

from typing import Dict, Any, List
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
import asyncio
import re
import os
from pathlib import Path

from src.tools import read_file, write_file, list_directory, search_files
from .communication import communicator, Message, MessageType
from src.utils.logger import get_logger

logger = get_logger(__name__)


class FileSubAgent:
    def __init__(self):
        self.llm = ChatOpenAI(model="gpt-4-turbo-preview")
        self.available_tools = [read_file, write_file, list_directory, search_files]
        self.agent_name = "file_agent"

        # Register with the communicator
        communicator.register_agent(self.agent_name, self)

    async def execute_task(
        self, task: str, context: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """Execute file-related tasks."""
        logger.info("file_agent: execute_task start task='%s'", task)
        # First check if we need information from other agents
        enhanced_context = await self._gather_context_from_other_agents(task, context)

        # Identify the type of file operation needed
        task_lower = task.lower()

        if any(kw in task_lower for kw in ["read", "show", "display", "content of"]):
            logger.info("file_agent: read branch")
            # Extract file path
            file_match = re.search(r'["\']([^"\']+\.(\w+))["\']', task)
            if file_match:
                file_path = file_match.group(1)
                try:
                    content = read_file(file_path)
                    return {
                        "status": "completed",
                        "results": [
                            {
                                "operation": "read_file",
                                "file_path": file_path,
                                "content_preview": content[:500]
                                + ("..." if len(content) > 500 else ""),
                                "full_content_available": len(content) <= 500,
                            }
                        ],
                        "summary": f"Read file {file_path}",
                    }
                except Exception as e:
                    logger.exception("file_agent: read_file failed path=%s", file_path)
                    return {
                        "status": "error",
                        "results": [
                            {
                                "operation": "read_file",
                                "file_path": file_path,
                                "error": str(e),
                            }
                        ],
                        "summary": f"Failed to read file {file_path}",
                    }

        elif any(kw in task_lower for kw in ["write", "save", "create", "new file"]):
            logger.info("file_agent: write branch")
            # Extract file path and content pattern (simplified)
            result = self._parse_write_request(task)
            if result:
                file_path, content = result
                try:
                    success = write_file(file_path, content)
                    return {
                        "status": "completed" if success else "error",
                        "results": [
                            {
                                "operation": "write_file",
                                "file_path": file_path,
                                "success": success,
                            }
                        ],
                        "summary": f"{'Successfully' if success else 'Failed to'} write file {file_path}",
                    }
                except Exception as e:
                    logger.exception("file_agent: write_file failed path=%s", file_path)
                    return {
                        "status": "error",
                        "results": [
                            {
                                "operation": "write_file",
                                "file_path": file_path,
                                "error": str(e),
                            }
                        ],
                        "summary": f"Failed to write file {file_path}",
                    }

        elif any(kw in task_lower for kw in ["list", "show", "directory", "folder"]):
            logger.info("file_agent: list directory branch")
            # Extract directory path
            dir_match = re.search(r'["\']([^"\']+)["\']', task)
            if dir_match:
                dir_path = dir_match.group(1)
                try:
                    items = list_directory(dir_path)
                    return {
                        "status": "completed",
                        "results": [
                            {
                                "operation": "list_directory",
                                "directory": dir_path,
                                "items": items[:20],  # Limit to first 20 items
                                "project_structure": await self._get_project_structure(
                                    dir_path
                                ),
                            }
                        ],
                        "summary": f"Listed directory {dir_path} with {len(items)} items",
                    }
                except Exception as e:
                    logger.exception("file_agent: list_directory failed path=%s", dir_path)
                    return {
                        "status": "error",
                        "results": [
                            {
                                "operation": "list_directory",
                                "directory": dir_path,
                                "error": str(e),
                            }
                        ],
                        "summary": f"Failed to list directory {dir_path}",
                    }

        elif any(kw in task_lower for kw in ["search", "find file", "locate"]):
            logger.info("file_agent: search files branch")
            # Extract root path and pattern
            search_match = re.search(
                r'in ["\']([^"\']+)["\'].*["\']([^"\']+)["\']', task
            )
            if search_match:
                root_path, pattern = search_match.groups()
                try:
                    files = search_files(root_path, pattern)
                    return {
                        "status": "completed",
                        "results": [
                            {
                                "operation": "search_files",
                                "root_path": root_path,
                                "pattern": pattern,
                                "matches": files[:10],  # Limit to first 10 matches
                            }
                        ],
                        "summary": f"Found {len(files)} files matching '{pattern}' in {root_path}",
                    }
                except Exception as e:
                    logger.exception(
                        "file_agent: search_files failed root=%s pattern=%s",
                        root_path,
                        pattern,
                    )
                    return {
                        "status": "error",
                        "results": [
                            {
                                "operation": "search_files",
                                "root_path": root_path,
                                "pattern": pattern,
                                "error": str(e),
                            }
                        ],
                        "summary": f"Failed to search files in {root_path}",
                    }

        else:
            logger.info("file_agent: general branch")
            return {
                "status": "completed",
                "results": [
                    {
                        "operation": "file_general",
                        "task": task,
                        "message": "General file operation processed",
                        "context": enhanced_context,
                    }
                ],
                "summary": "Processed general file task",
            }

    def _parse_write_request(self, task: str):
        """Parse a write request to extract file path and content."""
        # This is a simplified parser - in real implementation this would be more robust
        import re

        # Look for file path and content in the task
        path_match = re.search(r'["\']([^"\']+\.\w+)["\']', task)
        if path_match:
            file_path = path_match.group(1)
            # Simplified content extraction - in reality this would require more sophisticated parsing
            content = f"Content for {file_path} (auto-generated by agent)\nThis is based on request: {task}"
            return file_path, content

        return None

    async def _gather_context_from_other_agents(
        self, task: str, context: Dict[str, Any] = None
    ) -> str:
        """Gather context from other agents if needed."""
        # Determine if we need additional context
        if any(
            kw in task.lower() for kw in ["code analysis", "dependencies", "imports"]
        ):
            try:
                # Ask the code agent for code analysis
                code_context = await communicator.send_request_and_wait(
                    self.agent_name,
                    "code_agent",
                    {"request": "analyze_code", "file_path": task},
                )

                if code_context and code_context.get("status") == "success":
                    return f"Code analysis: {code_context.get('analysis', {})}"
            except Exception as e:
                logger.exception("file_agent: context request to code agent failed")

        return "No additional context retrieved"

    async def _get_project_structure(self, root_path: str) -> Dict[str, Any]:
        """Get project structure from a directory."""
        structure = {"directories": [], "files": [], "python_files": [], "size": 0}

        try:
            root = Path(root_path)
            for item in root.rglob("*"):
                if item.is_file():
                    rel_path = str(item.relative_to(root))
                    structure["files"].append(rel_path)

                    if rel_path.endswith(".py"):
                        structure["python_files"].append(rel_path)

                    try:
                        structure["size"] += item.stat().st_size
                    except OSError:
                        # Skip files that can't be accessed
                        pass
                elif item.is_dir():
                    rel_path = str(item.relative_to(root))
                    # Skip hidden directories
                    if not rel_path.startswith("."):
                        structure["directories"].append(rel_path)
        except Exception as e:
            logger.exception("file_agent: get_project_structure failed path=%s", root_path)

        return structure

    def receive_message(self, message: Message) -> Dict[str, Any]:
        """Receive and process messages from other agents."""
        logger.info("file_agent: receive_message type=%s", message.message_type)
        if message.message_type == MessageType.REQUEST:
            request_type = message.content.get("request", "")

            if request_type == "get_project_structure":
                original_task = message.content.get("original_task", "")
                # Extract path from task if available
                path_match = re.search(r'["\']([^"\']+)["\']', original_task)
                path = path_match.group(1) if path_match else "./"

                try:
                    structure = self._get_project_structure(path)
                    return {
                        "status": "success",
                        "structure": structure,
                        "message": f"Project structure for {path} retrieved",
                    }
                except Exception as e:
                    return {"status": "error", "error": str(e)}

        return {"status": "received", "message": "Message processed"}
