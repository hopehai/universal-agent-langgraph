"""Task Sub-Agent for the Universal Agent with LangGraph."""

from typing import Dict, Any, List
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
import asyncio
import re

from src.tools import (
    create_task,
    update_task,
    list_tasks,
    mark_task_completed,
    get_task_summary,
)
from .communication import communicator, Message, MessageType
from src.utils.logger import get_logger

logger = get_logger(__name__)


class TaskSubAgent:
    def __init__(self):
        self.llm = ChatOpenAI(model="gpt-4-turbo-preview")
        self.available_tools = [
            create_task,
            update_task,
            list_tasks,
            mark_task_completed,
            get_task_summary,
        ]
        self.agent_name = "task_agent"

        # Register with the communicator
        communicator.register_agent(self.agent_name, self)

    async def execute_task(
        self, task: str, context: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """Execute task management-related tasks."""
        logger.info("task_agent: execute_task start task='%s'", task)
        # First check if we need information from other agents
        enhanced_context = await self._gather_context_from_other_agents(task, context)

        task_lower = task.lower()

        if any(kw in task_lower for kw in ["create", "add", "new task", "make task"]):
            logger.info("task_agent: create task branch")
            # Extract task details
            title, description, priority = self._parse_task_details(task)
            try:
                task_obj = create_task(title, description, priority)
                return {
                    "status": "completed",
                    "results": [
                        {
                            "operation": "create_task",
                            "task_id": task_obj.get("id"),
                            "title": title,
                            "description": description,
                            "priority": priority,
                            "context_used": enhanced_context,
                        }
                    ],
                    "summary": f"Created task '{title}' with ID {task_obj.get('id')}",
                }
            except Exception as e:
                logger.exception("task_agent: create_task failed")
                return {
                    "status": "error",
                    "results": [{"operation": "create_task", "error": str(e)}],
                    "summary": f"Failed to create task: {str(e)}",
                }

        elif any(kw in task_lower for kw in ["update", "modify", "change", "edit"]):
            logger.info("task_agent: update task branch")
            # Extract task ID and updates
            task_id, updates = self._parse_task_update(task)
            if task_id:
                try:
                    updated_task = update_task(task_id, **updates)
                    if updated_task:
                        return {
                            "status": "completed",
                            "results": [
                                {
                                    "operation": "update_task",
                                    "task_id": task_id,
                                    "updates": updates,
                                    "updated_task": updated_task,
                                    "context_used": enhanced_context,
                                }
                            ],
                            "summary": f"Updated task {task_id}",
                        }
                    else:
                        return {
                            "status": "error",
                            "results": [
                                {
                                    "operation": "update_task",
                                    "task_id": task_id,
                                    "error": "Task not found",
                                }
                            ],
                            "summary": f"Could not find task {task_id} to update",
                        }
                except Exception as e:
                    logger.exception("task_agent: update_task failed task_id=%s", task_id)
                    return {
                        "status": "error",
                        "results": [
                            {
                                "operation": "update_task",
                                "task_id": task_id,
                                "error": str(e),
                            }
                        ],
                        "summary": f"Failed to update task {task_id}: {str(e)}",
                    }

        elif any(kw in task_lower for kw in ["list", "show", "view", "all tasks"]):
            logger.info("task_agent: list tasks branch")
            # Determine filtering criteria
            status_filter, priority_filter = self._parse_task_filters(task)
            try:
                tasks = list_tasks(status=status_filter, priority=priority_filter)
                return {
                    "status": "completed",
                    "results": [
                        {
                            "operation": "list_tasks",
                            "filters": {
                                "status": status_filter,
                                "priority": priority_filter,
                            },
                            "task_count": len(tasks),
                            "tasks": tasks[:10],  # Limit to first 10 tasks
                            "context_used": enhanced_context,
                        }
                    ],
                    "summary": f"Found {len(tasks)} tasks",
                }
            except Exception as e:
                logger.exception("task_agent: list_tasks failed")
                return {
                    "status": "error",
                    "results": [{"operation": "list_tasks", "error": str(e)}],
                    "summary": f"Failed to list tasks: {str(e)}",
                }

        elif any(
            kw in task_lower for kw in ["complete", "done", "finished", "mark as done"]
        ):
            logger.info("task_agent: complete task branch")
            # Extract task ID
            task_id = self._parse_task_id(task)
            if task_id:
                try:
                    completed_task = mark_task_completed(task_id)
                    if completed_task:
                        return {
                            "status": "completed",
                            "results": [
                                {
                                    "operation": "mark_task_completed",
                                    "task_id": task_id,
                                    "completed_task": completed_task,
                                    "context_used": enhanced_context,
                                }
                            ],
                            "summary": f"Marked task {task_id} as completed",
                        }
                    else:
                        return {
                            "status": "error",
                            "results": [
                                {
                                    "operation": "mark_task_completed",
                                    "task_id": task_id,
                                    "error": "Task not found",
                                }
                            ],
                            "summary": f"Could not find task {task_id} to mark as complete",
                        }
                except Exception as e:
                    logger.exception(
                        "task_agent: mark_task_completed failed task_id=%s", task_id
                    )
                    return {
                        "status": "error",
                        "results": [
                            {
                                "operation": "mark_task_completed",
                                "task_id": task_id,
                                "error": str(e),
                            }
                        ],
                        "summary": f"Failed to complete task {task_id}: {str(e)}",
                    }

        elif any(kw in task_lower for kw in ["summary", "overview", "stats"]):
            logger.info("task_agent: summary branch")
            try:
                summary = get_task_summary()
                return {
                    "status": "completed",
                    "results": [
                        {
                            "operation": "get_task_summary",
                            "summary": summary,
                            "context_used": enhanced_context,
                        }
                    ],
                    "summary": f"Task summary - Total: {summary['total']}, Pending: {summary['pending']}, Completed: {summary['completed']}",
                }
            except Exception as e:
                logger.exception("task_agent: get_task_summary failed")
                return {
                    "status": "error",
                    "results": [{"operation": "get_task_summary", "error": str(e)}],
                    "summary": f"Failed to get task summary: {str(e)}",
                }

        else:
            logger.info("task_agent: general branch")
            return {
                "status": "completed",
                "results": [
                    {
                        "operation": "task_general",
                        "task": task,
                        "message": "General task operation processed",
                        "context": enhanced_context,
                    }
                ],
                "summary": "Processed general task management request",
            }

    def _parse_task_details(self, task: str) -> tuple:
        """Extract title, description, and priority from task."""
        # Simplified parsing
        import re

        # Extract title (everything after common phrases)
        phrases = ["create", "add", "new task:", "make", "add task:"]
        title = task
        for phrase in phrases:
            if phrase in task.lower():
                title = task.lower().split(phrase, 1)[1].strip()
                break

        # Extract priority if mentioned
        priority = "medium"
        if any(kw in task.lower() for kw in ["high", "urgent", "important"]):
            priority = "high"
        elif any(kw in task.lower() for kw in ["low", "not urgent"]):
            priority = "low"

        return title[:50], f"Details for: {task}", priority

    def _parse_task_update(self, task: str) -> tuple:
        """Extract task ID and update details."""
        # This is simplified - in real implementation this would be more sophisticated
        task_id = self._parse_task_id(task)
        # Extract status or other updates
        updates = {}
        if "complete" in task.lower() or "done" in task.lower():
            updates["status"] = "completed"
        elif "in progress" in task.lower() or "working" in task.lower():
            updates["status"] = "in_progress"

        return task_id, updates

    def _parse_task_id(self, task: str) -> int:
        """Extract task ID from task string."""
        import re

        # Look for digits in the task (simplified)
        nums = re.findall(r"\d+", task)
        if nums:
            return int(nums[0])  # Return first number found as task ID
        return None

    def _parse_task_filters(self, task: str) -> tuple:
        """Extract status and priority filters."""
        status = None
        priority = None

        if "pending" in task.lower() or "not done" in task.lower():
            status = "pending"
        elif "completed" in task.lower() or "done" in task.lower():
            status = "completed"
        elif "in progress" in task.lower():
            status = "in_progress"

        if "high priority" in task.lower() or "urgent" in task.lower():
            priority = "high"
        elif "low priority" in task.lower():
            priority = "low"

        return status, priority

    async def _gather_context_from_other_agents(
        self, task: str, context: Dict[str, Any] = None
    ) -> str:
        """Gather context from other agents if needed."""
        # Determine if we need additional context
        if any(kw in task.lower() for kw in ["code", "file", "web", "project"]):
            try:
                # Ask agents for context about the project or related tasks
                responses = await communicator.broadcast_request(
                    self.agent_name,
                    {"request": "provide_context", "task": task},
                    target_agents=["file_agent", "code_agent", "web_agent"],
                )

                context_info = []
                for resp in responses:
                    if resp.get("status") == "success":
                        context_info.append(resp.get("info", ""))

                if context_info:
                    return (
                        f"Related context from other agents: {'; '.join(context_info)}"
                    )
            except Exception as e:
                logger.exception("task_agent: gather context failed")

        return "No additional context retrieved"

    def receive_message(self, message: Message) -> Dict[str, Any]:
        """Receive and process messages from other agents."""
        logger.info("task_agent: receive_message type=%s", message.message_type)
        if message.message_type == MessageType.REQUEST:
            request_type = message.content.get("request", "")

            if request_type == "get_task_summary":
                try:
                    summary = get_task_summary()
                    return {
                        "status": "success",
                        "summary": summary,
                        "message": "Task summary provided",
                    }
                except Exception as e:
                    return {"status": "error", "error": str(e)}
            elif request_type == "provide_context":
                # Provide context based on task info
                task_summary = get_task_summary()
                return {
                    "status": "success",
                    "info": f"Current task stats: {task_summary}",
                    "message": "Context provided",
                }

        return {"status": "received", "message": "Message processed"}
