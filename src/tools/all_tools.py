"""Functions to get all tools for the Universal Agent."""

from .file_operations import read_file, write_file, list_directory, search_files
from .code_tools import analyze_python_code, extract_imports, format_python_code
from .web_tools import web_search, web_fetch, extract_links, get_page_title
from .bash_tools import execute_bash, execute_safe_bash
from .task_tools import (
    create_task,
    update_task,
    list_tasks,
    mark_task_completed,
    get_task_summary,
)


def get_all_tools():
    """Get all available tools for the agent."""
    return {
        # File operations
        "read_file": read_file,
        "write_file": write_file,
        "list_directory": list_directory,
        "search_files": search_files,
        # Code analysis
        "analyze_python_code": analyze_python_code,
        "extract_imports": extract_imports,
        "format_python_code": format_python_code,
        # Web services
        "web_search": web_search,
        "web_fetch": web_fetch,
        "extract_links": extract_links,
        "get_page_title": get_page_title,
        # System commands
        "execute_bash": execute_bash,
        "execute_safe_bash": execute_safe_bash,
        # Task management
        "create_task": create_task,
        "update_task": update_task,
        "list_tasks": list_tasks,
        "mark_task_completed": mark_task_completed,
        "get_task_summary": get_task_summary,
    }
