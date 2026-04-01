"""Agent memory helpers: load context, persist structured memory, and markdown notes."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

MEMORY_JSON_PATH = Path("./memory.json")
MEMORY_MD_PATH = Path("./memory_notes.md")


def load_memory_store() -> Dict[str, Any]:
    """Load memory json store safely."""
    if not MEMORY_JSON_PATH.exists():
        return {"conversations": []}
    try:
        return json.loads(MEMORY_JSON_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"conversations": []}


def save_memory_store(store: Dict[str, Any]) -> None:
    """Save memory json store."""
    MEMORY_JSON_PATH.write_text(
        json.dumps(store, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def append_memory_markdown(entry_markdown: str) -> None:
    """Append one memory entry into markdown memory notes."""
    MEMORY_MD_PATH.parent.mkdir(parents=True, exist_ok=True)
    prefix = "\n\n" if MEMORY_MD_PATH.exists() and MEMORY_MD_PATH.stat().st_size > 0 else ""
    MEMORY_MD_PATH.open("a", encoding="utf-8").write(prefix + entry_markdown.strip() + "\n")


def build_memory_context(max_entries: int = 6, max_chars: int = 2200) -> str:
    """Build compact context text from recent structured memories."""
    store = load_memory_store()
    conversations = store.get("conversations", [])
    if not conversations:
        return ""

    lines: List[str] = []
    for item in conversations[-max_entries:]:
        summary = item.get("structured_summary", {})
        task = item.get("task", "")
        intent = summary.get("intent", "")
        skills = ", ".join(summary.get("skills_used", []))
        agents = ", ".join(summary.get("subagents_used", []))
        key_facts = "; ".join(summary.get("key_facts", [])[:2])
        hint = "; ".join(summary.get("next_time_hints", [])[:1])

        line = (
            f"- task={task}; intent={intent}; skills=[{skills}]; "
            f"subagents=[{agents}]; facts={key_facts}; hint={hint}"
        )
        lines.append(line)

    context = "Recent memory:\n" + "\n".join(lines)
    return context[:max_chars]


def make_memory_markdown_entry(
    timestamp: str,
    session_id: str,
    task: str,
    structured_summary: Dict[str, Any],
) -> str:
    """Render structured summary to markdown entry."""
    intent = structured_summary.get("intent", "")
    actions_taken = structured_summary.get("actions_taken", [])
    skills_used = structured_summary.get("skills_used", [])
    subagents_used = structured_summary.get("subagents_used", [])
    key_facts = structured_summary.get("key_facts", [])
    next_hints = structured_summary.get("next_time_hints", [])

    def _lines(items: List[str]) -> str:
        if not items:
            return "- (none)"
        return "\n".join(f"- {x}" for x in items)

    return (
        f"## {timestamp} | session={session_id}\n"
        f"### Task\n{task}\n\n"
        f"### Intent\n{intent}\n\n"
        f"### Actions Taken\n{_lines(actions_taken)}\n\n"
        f"### Skills Used\n{_lines(skills_used)}\n\n"
        f"### Subagents Used\n{_lines(subagents_used)}\n\n"
        f"### Key Facts\n{_lines(key_facts)}\n\n"
        f"### Next Time Hints\n{_lines(next_hints)}"
    )
