"""Code analysis tools for the Universal Agent with LangGraph."""

import ast
import black
from typing import Dict, List, Optional, Tuple
from pathlib import Path


def analyze_python_code(file_path: str) -> Dict:
    """Analyze a Python file and return metadata about its contents."""
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    tree = parse_ast(content)

    analysis = {
        "imports": [],
        "functions": [],
        "classes": [],
        "docstrings": [],
        "line_count": len(content.splitlines()),
        "function_count": 0,
        "class_count": 0,
        "import_count": 0,
    }

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                analysis["imports"].append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            for alias in node.names:
                analysis["imports"].append(f"{module}.{alias.name}")
        elif isinstance(node, ast.FunctionDef):
            func_info = {
                "name": node.name,
                "line": node.lineno,
                "args": [arg.arg for arg in node.args.args if arg.arg != "self"],
                "docstring": ast.get_docstring(node),
                "decorators": [ast.unparse(dec) for dec in node.decorator_list],
            }
            analysis["functions"].append(func_info)
            analysis["function_count"] += 1
        elif isinstance(node, ast.AsyncFunctionDef):
            func_info = {
                "name": node.name,
                "line": node.lineno,
                "args": [arg.arg for arg in node.args.args if arg.arg != "self"],
                "docstring": ast.get_docstring(node),
                "decorators": [ast.unparse(dec) for dec in node.decorator_list],
                "async": True,
            }
            analysis["functions"].append(func_info)
            analysis["function_count"] += 1
        elif isinstance(node, ast.ClassDef):
            class_info = {
                "name": node.name,
                "line": node.lineno,
                "methods": [],
                "docstring": ast.get_docstring(node),
                "decorators": [ast.unparse(dec) for dec in node.decorator_list],
            }

            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    method_info = {
                        "name": item.name,
                        "line": item.lineno,
                        "args": [
                            arg.arg for arg in item.args.args if arg.arg != "self"
                        ],
                        "docstring": ast.get_docstring(item),
                        "decorators": [ast.unparse(dec) for dec in item.decorator_list],
                    }
                    class_info["methods"].append(method_info)

            analysis["classes"].append(class_info)
            analysis["class_count"] += 1

    analysis["import_count"] = len(analysis["imports"])

    return analysis


def parse_ast(code: str) -> ast.AST:
    """Parse Python code into an Abstract Syntax Tree."""
    try:
        return ast.parse(code)
    except SyntaxError as e:
        raise ValueError(f"Syntax error in code: {str(e)}")


def extract_imports(file_path: str) -> List[str]:
    """Extract all import statements from a Python file."""
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    tree = parse_ast(content)
    imports = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            for alias in node.names:
                imports.append(f"from {module} import {alias.name}")

    return imports


def format_python_code(code: str, line_length: int = 88) -> str:
    """Format Python code using black."""
    try:
        formatted_code = black.format_str(
            code, mode=black.FileMode(line_length=line_length)
        )
        return formatted_code
    except Exception as e:
        # If black fails, return original code
        return code


def get_function_definitions(code: str) -> List[Dict]:
    """Extract function definitions from Python code."""
    tree = parse_ast(code)
    functions = []

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            func_info = {
                "name": node.name,
                "start_line": node.lineno,
                "end_line": _get_last_line(node),
                "args": [arg.arg for arg in node.args.args],
                "docstring": ast.get_docstring(node),
                "decorators": [ast.unparse(dec) for dec in node.decorator_list],
                "async": isinstance(node, ast.AsyncFunctionDef),
                "source": ast.get_source_segment(code, node),
            }
            functions.append(func_info)

    return functions


def get_class_definitions(code: str) -> List[Dict]:
    """Extract class definitions from Python code."""
    tree = parse_ast(code)
    classes = []

    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            class_info = {
                "name": node.name,
                "start_line": node.lineno,
                "end_line": _get_last_line(node),
                "docstring": ast.get_docstring(node),
                "decorators": [ast.unparse(dec) for dec in node.decorator_list],
                "methods": [],
            }

            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    method_info = {
                        "name": item.name,
                        "start_line": item.lineno,
                        "end_line": _get_last_line(item),
                        "args": [arg.arg for arg in item.args.args],
                        "docstring": ast.get_docstring(item),
                        "decorators": [ast.unparse(dec) for dec in item.decorator_list],
                        "async": isinstance(item, ast.AsyncFunctionDef),
                    }
                    class_info["methods"].append(method_info)

            classes.append(class_info)

    return classes


def _get_last_line(node):
    """Helper function to get the last line of an AST node."""
    max_line = node.lineno
    for child in ast.walk(node):
        if hasattr(child, "lineno") and child.lineno > max_line:
            max_line = child.lineno
    return max_line
