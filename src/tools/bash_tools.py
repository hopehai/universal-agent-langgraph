"""Bash command execution tools for the Universal Agent with LangGraph."""

import subprocess
from typing import Union


def execute_bash(command: str) -> str:
    """Execute a bash command safely and return the output."""
    # Validate command to prevent dangerous operations
    dangerous_commands = [
        "rm -rf /",
        "rm -rf ~",
        "rm -rf .",
        "mv / /dev/null",
        "dd",
        "mkfs",
    ]

    # Check if the command contains dangerous patterns
    for danger in dangerous_commands:
        if danger in command:
            return f"Error: Dangerous command blocked: {command}"

    # Block commands that start with certain patterns
    if command.strip().startswith(("sudo ", "su ", "dd ", "mkfs ")):
        return f"Error: Potentially dangerous command blocked: {command}"

    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=30,  # 30 second timeout
            check=False,  # Don't raise exception on non-zero exit codes
        )

        output_parts = []
        if result.stdout:
            output_parts.append(f"STDOUT:\n{result.stdout}")
        if result.stderr:
            output_parts.append(f"STDERR:\n{result.stderr}")

        if result.returncode != 0:
            output_parts.append(f"RETURN CODE: {result.returncode}")

        return (
            "\n---\n".join(output_parts)
            if output_parts
            else f"Command completed with return code {result.returncode}"
        )

    except subprocess.TimeoutExpired:
        return f"Error: Command timed out after 30 seconds:\n{command}"
    except Exception as e:
        return f"Error executing command '{command}': {str(e)}"


def execute_safe_bash(command: str, allowed_commands: list = None) -> str:
    """Execute a bash command with additional safety restrictions."""
    if allowed_commands is None:
        # Default safe command list
        allowed_commands = [
            "ls",
            "pwd",
            "echo",
            "cat",
            "grep",
            "find",
            "head",
            "tail",
            "wc",
            "sort",
            "uniq",
            "diff",
            "cp",
            "mv",
            "mkdir",
            "touch",
            "date",
            "whoami",
            "hostname",
            "ps",
            "top",
            "free",
            "df",
            "du",
        ]

    # Check if the command is in the allowed list
    first_word = command.split()[0] if command.split() else ""
    if first_word not in allowed_commands:
        return f"Error: Command '{first_word}' is not in the allowed list"

    return execute_bash(command)
