"""File operations tools for the Universal Agent with LangGraph."""

import os
from pathlib import Path
from typing import List, Optional
import fnmatch


def read_file(file_path: str) -> str:
    """Read the content of a file."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File does not exist: {file_path}")

    if not path.is_file():
        raise ValueError(f"Path is not a file: {file_path}")

    # Check file size to avoid reading huge files
    if path.stat().st_size > 1024 * 1024:  # 1MB limit
        raise ValueError(
            f"File too large to read: {file_path}. Size: {path.stat().st_size} bytes"
        )

    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except UnicodeDecodeError:
        raise ValueError(f"Cannot decode file as UTF-8: {file_path}")


def write_file(file_path: str, content: str, backup: bool = True) -> bool:
    """Write content to a file, optionally creating a backup."""
    path = Path(file_path)

    # Create parent directories if they don't exist
    path.parent.mkdir(parents=True, exist_ok=True)

    # Create backup if requested and file exists
    if backup and path.exists():
        backup_path = path.with_suffix(path.suffix + ".backup")
        backup_path.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")

    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return True
    except Exception as e:
        raise RuntimeError(f"Failed to write file {file_path}: {str(e)}")


def list_directory(dir_path: str, include_hidden: bool = False) -> List[str]:
    """List files and directories in a directory."""
    path = Path(dir_path)

    if not path.exists():
        raise FileNotFoundError(f"Directory does not exist: {dir_path}")

    if not path.is_dir():
        raise ValueError(f"Path is not a directory: {dir_path}")

    items = []
    for item in path.iterdir():
        if not include_hidden and item.name.startswith("."):
            continue
        items.append(str(item))

    return sorted(items)


def search_files(root_path: str, pattern: str, max_results: int = 100) -> List[str]:
    """Search for files matching a pattern."""
    path = Path(root_path)

    if not path.exists():
        raise FileNotFoundError(f"Directory does not exist: {root_path}")

    if not path.is_dir():
        raise ValueError(f"Path is not a directory: {root_path}")

    matches = []
    for root, dirs, files in os.walk(path):
        # Skip hidden directories
        dirs[:] = [d for d in dirs if not d.startswith(".")]

        for file in files:
            if fnmatch.fnmatch(file, pattern):
                matches.append(os.path.join(root, file))

                if len(matches) >= max_results:
                    return matches

    return matches
