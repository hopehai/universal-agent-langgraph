"""Tool execution node for the Universal Agent with LangGraph."""

import asyncio
import os
from typing import Dict, Any, List
from src.states.agent_state import AgentState
from src.utils.logger import get_logger
from src.tools import (
    read_file,
    write_file,
    list_directory,
    search_files,
    analyze_python_code,
    extract_imports,
    format_python_code,
    web_search,
    web_fetch,
    extract_links,
    get_page_title,
    execute_bash,
    execute_safe_bash,
    create_task,
    update_task,
    list_tasks,
    mark_task_completed,
    get_task_summary,
)

# Initialize LLM with configurable base URL for any tool that might need it
api_base = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
logger = get_logger(__name__)

# Mapping of tool names to actual tool functions
TOOL_MAP = {
    # File operations
    "read_file": lambda p: read_file(p),
    "write_file": lambda p, c, b=True: write_file(p, c, b),
    "list_directory": lambda p: list_directory(p),
    "search_files": lambda r, p: search_files(r, p),
    # Code analysis
    "analyze_python_code": lambda p: analyze_python_code(p),
    "extract_imports": lambda p: extract_imports(p),
    "format_python_code": lambda c: format_python_code(c),
    # Web services
    "web_search": lambda q: web_search(q),
    "web_fetch": lambda u: web_fetch(u),
    "extract_links": lambda u: extract_links(u),
    "get_page_title": lambda u: get_page_title(u),
    # System commands
    "execute_bash": lambda c: execute_bash(c),
    "execute_safe_bash": lambda c: execute_safe_bash(c),
    # Task management
    "create_task": lambda t, d="", p="medium": create_task(t, d, p),
    "update_task": lambda tid, **u: update_task(tid, **u),
    "list_tasks": lambda s=None, p=None: list_tasks(s, p),
    "mark_task_completed": lambda tid: mark_task_completed(tid),
    "get_task_summary": lambda: get_task_summary(),
}


async def tool_executor(state: AgentState) -> Dict[str, Any]:
    """Execute the tools determined by the router node."""
    logger.info("tool_executor: start")

    active_tools = state.active_tools
    current_task = state.current_task
    logger.info(
        "tool_executor: active_tools=%s current_task='%s'",
        active_tools,
        current_task,
    )

    results = []
    thoughts = state.thoughts or []

    # Add initial thought
    thoughts.append(
        f"Preparing to execute tools: {', '.join(active_tools) if active_tools else 'no specific tools identified'}"
    )

    if not active_tools:
        logger.info("tool_executor: no active tools, general processing")
        # If no specific tools were identified, we might want to use general processing
        results.append(
            {
                "tool": "general_processing",
                "result": "No specific tools identified, proceeding with general analysis",
            }
        )
        thoughts.append(
            "No specific tools identified, proceeding with general response generation"
        )
    else:
        # Based on the user query, dynamically determine which specific tool functions to call
        # This is a simplified version - in a full implementation, we'd parse the user request
        # to extract specific parameters for each tool

        content_lower = current_task.lower()

        # Execute relevant tools based on content
        if any(kw in content_lower for kw in ["read", "file", "content"]):
            logger.info("tool_executor: read_file branch")
            # Find file path mentioned in the query (simplified)
            import re

            file_match = re.search(
                r'[\'"]([^\'"]+\.(py|txt|json|md|csv))[\'"]', current_task
            )
            if file_match:
                file_path = file_match.group(1)
                try:
                    result = read_file(file_path)
                    results.append(
                        {
                            "tool": "read_file",
                            "params": {"file_path": file_path},
                            "result": result[:500] + "..."
                            if len(result) > 500
                            else result,  # Truncate long results
                        }
                    )
                    thoughts.append(f"Successfully read file: {file_path}")
                except Exception as e:
                    logger.exception("tool_executor: read_file failed")
                    results.append(
                        {
                            "tool": "read_file",
                            "params": {"file_path": file_path},
                            "result": f"Error reading file: {str(e)}",
                        }
                    )
                    thoughts.append(f"Error reading file {file_path}: {str(e)}")

        if any(kw in content_lower for kw in ["list", "directory", "folder"]):
            logger.info("tool_executor: list_directory branch")
            # Find directory path mentioned in the query
            import re

            dir_match = re.search(r'[\'"]([^\'"]+)[\'"]', current_task)
            if dir_match:
                dir_path = dir_match.group(1)
                try:
                    result = list_directory(dir_path)
                    results.append(
                        {
                            "tool": "list_directory",
                            "params": {"dir_path": dir_path},
                            "result": result[:20],  # Limit to first 20 items
                        }
                    )
                    thoughts.append(f"Successfully listed directory: {dir_path}")
                except Exception as e:
                    logger.exception("tool_executor: list_directory failed")
                    results.append(
                        {
                            "tool": "list_directory",
                            "params": {"dir_path": dir_path},
                            "result": f"Error listing directory: {str(e)}",
                        }
                    )
                    thoughts.append(f"Error listing directory {dir_path}: {str(e)}")

        if any(kw in content_lower for kw in ["search", "web", "google"]):
            logger.info("tool_executor: web_search branch")
            # Extract search query from the request
            # Remove common phrases to get the search query
            search_query = current_task
            for phrase in [
                "search for",
                "find",
                "lookup",
                "on the web",
                "using google",
            ]:
                search_query = search_query.replace(phrase, "").strip()

            if len(search_query) > 3:  # At least 3 characters for a meaningful query
                try:
                    result = web_search(search_query)
                    results.append(
                        {
                            "tool": "web_search",
                            "params": {"query": search_query},
                            "result": result,
                        }
                    )
                    thoughts.append(f"Performed web search for: {search_query}")
                except Exception as e:
                    logger.exception("tool_executor: web_search failed")
                    results.append(
                        {
                            "tool": "web_search",
                            "params": {"query": search_query},
                            "result": f"Error performing web search: {str(e)}",
                        }
                    )
                    thoughts.append(f"Error searching web for {search_query}: {str(e)}")

        if any(kw in content_lower for kw in ["code", "analyze", "python"]):
            logger.info("tool_executor: analyze_python_code branch")
            # Look for Python file paths
            import re

            py_file_match = re.search(r'[\'"]([^\'"]+\.py)[\'"]', current_task)
            if py_file_match:
                file_path = py_file_match.group(1)
                try:
                    result = analyze_python_code(file_path)
                    results.append(
                        {
                            "tool": "analyze_python_code",
                            "params": {"file_path": file_path},
                            "result": result,
                        }
                    )
                    thoughts.append(f"Analyzed Python code in: {file_path}")
                except Exception as e:
                    logger.exception("tool_executor: analyze_python_code failed")
                    results.append(
                        {
                            "tool": "analyze_python_code",
                            "params": {"file_path": file_path},
                            "result": f"Error analyzing code: {str(e)}",
                        }
                    )
                    thoughts.append(f"Error analyzing code in {file_path}: {str(e)}")

        if any(kw in content_lower for kw in ["execute", "run", "command", "bash"]):
            logger.info("tool_executor: execute_bash branch")
            # Look for command in the request
            import re

            # Find content after keywords like "execute", "run", "command"
            for keyword in ["execute", "run", "command", "bash"]:
                pos = current_task.lower().find(keyword)
                if pos != -1:
                    command = current_task[pos + len(keyword) :].strip(" :")
                    if command and len(command) > 1:
                        try:
                            result = execute_bash(command)
                            results.append(
                                {
                                    "tool": "execute_bash",
                                    "params": {"command": command},
                                    "result": result[:1000] + "..."
                                    if len(result) > 1000
                                    else result,
                                }
                            )
                            thoughts.append(f"Executed command: {command}")
                        except Exception as e:
                            logger.exception("tool_executor: execute_bash failed")
                            results.append(
                                {
                                    "tool": "execute_bash",
                                    "params": {"command": command},
                                    "result": f"Error executing command: {str(e)}",
                                }
                            )
                            thoughts.append(
                                f"Error executing command {command}: {str(e)}"
                            )
                    break

    # Add final thought
    thoughts.append(f"Completed tool execution. Got {len(results)} results.")
    logger.info("tool_executor: complete results=%d", len(results))

    return {"tool_results": results, "thoughts": thoughts}
