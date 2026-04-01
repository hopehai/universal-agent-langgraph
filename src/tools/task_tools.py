"""Task management tools for the Universal Agent with LangGraph."""

import json
from datetime import datetime
from typing import Dict, List, Optional
from pathlib import Path

# Global task storage (in a real implementation this would be in a database)
TASKS_FILE = Path("./tasks.json")


def _load_tasks() -> List[Dict]:
    """Load tasks from storage."""
    if TASKS_FILE.exists():
        try:
            with open(TASKS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            return []
    return []


def _save_tasks(tasks: List[Dict]) -> None:
    """Save tasks to storage."""
    with open(TASKS_FILE, "w", encoding="utf-8") as f:
        json.dump(tasks, f, indent=2, ensure_ascii=False)


def create_task(
    title: str,
    description: str = "",
    priority: str = "medium",
    due_date: Optional[str] = None,
) -> Dict:
    """Create a new task."""
    tasks = _load_tasks()

    # Generate new ID
    new_id = max([t.get("id", 0) for t in tasks], default=0) + 1

    task = {
        "id": new_id,
        "title": title,
        "description": description,
        "priority": priority,  # 'low', 'medium', 'high'
        "status": "pending",  # 'pending', 'in_progress', 'completed'
        "created_at": datetime.now().isoformat(),
        "due_date": due_date,
        "completed_at": None,
    }

    tasks.append(task)
    _save_tasks(tasks)

    return task


def update_task(task_id: int, **updates) -> Optional[Dict]:
    """Update a task."""
    tasks = _load_tasks()

    for i, task in enumerate(tasks):
        if task["id"] == task_id:
            # Update only allowed fields
            allowed_fields = {
                "title",
                "description",
                "priority",
                "status",
                "due_date",
                "completed_at",
            }
            for key, value in updates.items():
                if key in allowed_fields:
                    tasks[i][key] = value

            # If status is set to completed, update completed_at
            if updates.get("status") == "completed" and not tasks[i].get(
                "completed_at"
            ):
                tasks[i]["completed_at"] = datetime.now().isoformat()

            _save_tasks(tasks)
            return tasks[i]

    return None


def list_tasks(
    status: Optional[str] = None, priority: Optional[str] = None
) -> List[Dict]:
    """List tasks with optional filtering."""
    tasks = _load_tasks()

    if status:
        tasks = [t for t in tasks if t.get("status") == status]

    if priority:
        tasks = [t for t in tasks if t.get("priority") == priority]

    return tasks


def mark_task_completed(task_id: int) -> Optional[Dict]:
    """Mark a task as completed."""
    return update_task(
        task_id, status="completed", completed_at=datetime.now().isoformat()
    )


def get_task_summary() -> Dict[str, int]:
    """Get a summary of all tasks."""
    tasks = _load_tasks()

    summary = {
        "total": len(tasks),
        "pending": 0,
        "in_progress": 0,
        "completed": 0,
        "high_priority": 0,
        "medium_priority": 0,
        "low_priority": 0,
    }

    for task in tasks:
        status = task.get("status", "pending")
        priority = task.get("priority", "medium")

        if status in summary:
            summary[status] += 1

        if priority in ["high", "medium", "low"]:
            summary[f"{priority}_priority"] += 1

    return summary


def delete_task(task_id: int) -> bool:
    """Delete a task."""
    tasks = _load_tasks()
    initial_len = len(tasks)

    tasks = [t for t in tasks if t["id"] != task_id]

    if len(tasks) < initial_len:
        _save_tasks(tasks)
        return True

    return False
