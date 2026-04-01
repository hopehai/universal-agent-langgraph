"""Skill executor for the Universal Agent with LangGraph."""

import os
from typing import Dict, Any, List
from .skill_parser import SkillRule
from src.sub_agents import CodeSubAgent, FileSubAgent, WebSubAgent, TaskSubAgent
from src.sub_agents.communication import communicator
from src.utils.logger import get_logger
import subprocess
import asyncio

# Initialize LLM with configurable base URL for any skill that might need it
api_base = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
logger = get_logger(__name__)


class SkillExecutor:
    """Executes skills based on matched rules."""

    def __init__(self):
        self.sub_agents = {
            "code": CodeSubAgent(),
            "file": FileSubAgent(),
            "web": WebSubAgent(),
            "task": TaskSubAgent(),
        }

        # Register agents with communicator
        for agent_name, agent_instance in self.sub_agents.items():
            communicator.register_agent(agent_name, agent_instance)

    async def execute_skill(self, rule: SkillRule, user_input: str) -> Dict[str, Any]:
        """Execute a skill based on the provided rule."""
        action = rule.action.lower()
        logger.info(
            "skill_executor: execute_skill rule=%s action=%s",
            rule.name,
            action,
        )

        if action == "call_agent":
            return await self._execute_call_agent(rule, user_input)
        elif action == "execute_command":
            return await self._execute_shell_command(rule, user_input)
        elif action == "read_file":
            return await self._execute_read_file(rule, user_input)
        elif action == "write_file":
            return await self._execute_write_file(rule, user_input)
        elif action == "run_script":
            return await self._execute_run_script(rule, user_input)
        else:
            return {
                "status": "error",
                "message": f"Unknown action: {action}",
                "rule_executed": rule.name,
                "user_input": user_input,
            }

    async def _execute_call_agent(
        self, rule: SkillRule, user_input: str
    ) -> Dict[str, Any]:
        """Execute a skill that calls a sub-agent."""
        agent_type = rule.parameters.get("agent", "code").lower()
        task_override = rule.parameters.get("task", user_input)

        if agent_type not in self.sub_agents:
            logger.error("skill_executor: unknown agent_type=%s", agent_type)
            return {
                "status": "error",
                "message": f"Unknown agent type: {agent_type}",
                "rule_executed": rule.name,
            }

        agent = self.sub_agents[agent_type]

        # Execute the task using the specified agent
        logger.info("skill_executor: calling agent=%s rule=%s", agent_type, rule.name)
        result = await agent.execute_task(
            task_override, context={"skill_rule": rule.__dict__}
        )

        return {
            "status": result.get("status", "completed"),
            "result": result,
            "rule_executed": rule.name,
            "agent_used": agent_type,
            "original_input": user_input,
        }

    async def _execute_shell_command(
        self, rule: SkillRule, user_input: str
    ) -> Dict[str, Any]:
        """Execute a shell command."""
        command = rule.parameters.get("command", "")
        if not command:
            # Try to extract command from user input if not explicitly defined
            command = user_input.replace(rule.trigger, "").strip()

        try:
            logger.info("skill_executor: execute_command command='%s'", command)
            result = subprocess.run(
                command, shell=True, capture_output=True, text=True, timeout=30
            )

            return {
                "status": "completed",
                "command": command,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "return_code": result.returncode,
                "rule_executed": rule.name,
                "original_input": user_input,
            }
        except subprocess.TimeoutExpired:
            logger.exception("skill_executor: command timeout")
            return {
                "status": "error",
                "message": "Command timed out after 30 seconds",
                "command": command,
                "rule_executed": rule.name,
            }
        except Exception as e:
            logger.exception("skill_executor: command execution failed")
            return {
                "status": "error",
                "message": f"Error executing command: {str(e)}",
                "command": command,
                "rule_executed": rule.name,
            }

    async def _execute_read_file(
        self, rule: SkillRule, user_input: str
    ) -> Dict[str, Any]:
        """Execute a skill that reads a file."""
        from src.tools import read_file

        file_path = rule.parameters.get("file_path", "")
        if not file_path:
            return {
                "status": "error",
                "message": "No file path specified in skill",
                "rule_executed": rule.name,
            }

        try:
            logger.info("skill_executor: read_file path=%s", file_path)
            content = read_file(file_path)
            return {
                "status": "completed",
                "file_path": file_path,
                "content": content,
                "rule_executed": rule.name,
                "original_input": user_input,
            }
        except Exception as e:
            logger.exception("skill_executor: read_file failed path=%s", file_path)
            return {
                "status": "error",
                "message": f"Error reading file: {str(e)}",
                "file_path": file_path,
                "rule_executed": rule.name,
            }

    async def _execute_write_file(
        self, rule: SkillRule, user_input: str
    ) -> Dict[str, Any]:
        """Execute a skill that writes to a file."""
        from src.tools import write_file

        file_path = rule.parameters.get("file_path", "")
        content = rule.parameters.get(
            "content", user_input.replace(rule.trigger, "").strip()
        )

        if not file_path:
            return {
                "status": "error",
                "message": "No file path specified in skill",
                "rule_executed": rule.name,
            }

        try:
            logger.info("skill_executor: write_file path=%s", file_path)
            success = write_file(file_path, content)
            return {
                "status": "completed" if success else "error",
                "file_path": file_path,
                "content_written": len(content),
                "success": success,
                "rule_executed": rule.name,
                "original_input": user_input,
            }
        except Exception as e:
            logger.exception("skill_executor: write_file failed path=%s", file_path)
            return {
                "status": "error",
                "message": f"Error writing file: {str(e)}",
                "file_path": file_path,
                "rule_executed": rule.name,
            }

    async def _execute_run_script(
        self, rule: SkillRule, user_input: str
    ) -> Dict[str, Any]:
        """Execute a script."""
        script_path = rule.parameters.get("script_path", "")
        script_args = rule.parameters.get("args", [])

        if not script_path:
            return {
                "status": "error",
                "message": "No script path specified in skill",
                "rule_executed": rule.name,
            }

        try:
            # Build the command to run the script
            cmd = [script_path] + script_args
            logger.info("skill_executor: run_script cmd=%s", cmd)
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)

            return {
                "status": "completed",
                "script_path": script_path,
                "script_args": script_args,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "return_code": result.returncode,
                "rule_executed": rule.name,
                "original_input": user_input,
            }
        except Exception as e:
            logger.exception("skill_executor: run_script failed path=%s", script_path)
            return {
                "status": "error",
                "message": f"Error running script: {str(e)}",
                "script_path": script_path,
                "rule_executed": rule.name,
            }

    async def execute_matching_skills(
        self, user_input: str, skill_registry
    ) -> List[Dict[str, Any]]:
        """Execute all skills that match the user input."""
        matching_rules = skill_registry.find_matching_skills(user_input)
        logger.info("skill_executor: matching_rules=%d", len(matching_rules))
        results = []

        for rule in matching_rules:
            result = await self.execute_skill(rule, user_input)
            results.append(result)

            # If it's a high-priority skill, we might want to stop after the first match
            if rule.priority > 10:  # Assuming high priority starts at 10
                logger.info(
                    "skill_executor: high-priority rule triggered stop rule=%s priority=%s",
                    rule.name,
                    rule.priority,
                )
                break

        return results
