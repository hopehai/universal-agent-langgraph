"""Memory update node for the Universal Agent with LangGraph."""

import asyncio
import os
import re
from typing import Dict, Any
from src.states.agent_state import AgentState
import json
from pathlib import Path
from datetime import datetime
from src.utils.logger import get_logger
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from src.utils.agent_memory import (
    load_memory_store,
    save_memory_store,
    append_memory_markdown,
    make_memory_markdown_entry,
)

logger = get_logger(__name__)

# Memory storage location
MEMORY_FILE = Path("./memory.json")

# Initialize LLM for memory distillation
api_base = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
llm = ChatOpenAI(
    model=os.getenv("OPENAI_MODEL", "gpt-4-turbo-preview"),
    temperature=0.1,
    base_url=api_base,
)


def _extract_used_subagents(tool_results: Any) -> list:
    used = []
    for item in tool_results or []:
        if isinstance(item, dict):
            sub = item.get("subagent")
            if sub:
                used.append(str(sub))
    return sorted(set(used))


def _extract_used_skills(skill_results: Any) -> list:
    used = []
    for item in skill_results or []:
        if isinstance(item, dict):
            name = item.get("rule_executed")
            if name:
                used.append(str(name))
    return sorted(set(used))


async def _distill_memory_with_llm(
    current_task: str,
    thoughts: Any,
    tool_results: Any,
    final_response: str,
    subagents_used: list,
    skills_used: list,
) -> Dict[str, Any]:
    """Distill one interaction into reusable structured memory."""
    prompt = (
        "You extract durable working memory for an autonomous agent. "
        "Return strict JSON only with keys: "
        "intent (string), actions_taken (array of short strings), "
        "skills_used (array), subagents_used (array), key_facts (array), "
        "next_time_hints (array)."
    )
    user_content = (
        f"Task: {current_task}\n"
        f"Thoughts: {thoughts}\n"
        f"Tool Results: {str(tool_results)[:3000]}\n"
        f"Final Response: {final_response[:1500]}\n"
        f"Observed subagents: {subagents_used}\n"
        f"Observed skills: {skills_used}"
    )

    try:
        resp = await llm.ainvoke(
            [SystemMessage(content=prompt), HumanMessage(content=user_content)]
        )
        raw = str(getattr(resp, "content", "")).strip()
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if not match:
            raise ValueError("no JSON object found")
        parsed = json.loads(match.group(0))
        parsed.setdefault("intent", current_task[:120])
        parsed.setdefault("actions_taken", [])
        parsed.setdefault("skills_used", skills_used)
        parsed.setdefault("subagents_used", subagents_used)
        parsed.setdefault("key_facts", [])
        parsed.setdefault("next_time_hints", [])
        if not parsed.get("skills_used"):
            parsed["skills_used"] = skills_used
        if not parsed.get("subagents_used"):
            parsed["subagents_used"] = subagents_used
        return parsed
    except Exception:
        logger.exception("memory: llm distillation failed, using fallback summary")
        return {
            "intent": current_task[:120],
            "actions_taken": ["Executed task with current workflow"],
            "skills_used": skills_used,
            "subagents_used": subagents_used,
            "key_facts": ["See tool_results for detailed evidence"],
            "next_time_hints": ["Reuse successful subagent/skill path when similar"],
        }


async def update_memory(state: AgentState) -> Dict[str, Any]:
    """Update the agent's memory with the current interaction."""
    logger.info("memory: start")

    current_task = state.current_task
    tool_results = state.tool_results
    final_response = state.final_response
    session_id = state.session_id
    thoughts = getattr(state, "thoughts", [])
    skill_results = getattr(state, "skill_results", [])
    logger.info(
        "memory: session_id=%s task='%s' tool_results=%d",
        session_id,
        current_task,
        len(tool_results) if tool_results else 0,
    )

    # Load existing memory
    memory = load_memory_store()

    subagents_used = _extract_used_subagents(tool_results)
    skills_used = _extract_used_skills(skill_results)
    structured_summary = await _distill_memory_with_llm(
        current_task,
        thoughts,
        tool_results,
        final_response,
        subagents_used,
        skills_used,
    )

    # Create new memory entry
    memory_entry = {
        "timestamp": datetime.now().isoformat(),
        "session_id": session_id,
        "task": current_task,
        "results": tool_results[-5:],  # Store last 5 tool results
        "response": final_response[-500:]
        if final_response
        else "",  # Store last 500 chars
        "related_topics": extract_topics(current_task),
        "structured_summary": structured_summary,
    }

    # Add to memory under a unique key
    if "conversations" not in memory:
        memory["conversations"] = []

    memory["conversations"].append(memory_entry)

    # Keep only recent memories to avoid growing indefinitely
    memory["conversations"] = memory["conversations"][
        -50:
    ]  # Keep last 50 conversations

    # Save memory
    try:
        save_memory_store(memory)

        entry_md = make_memory_markdown_entry(
            timestamp=memory_entry["timestamp"],
            session_id=session_id,
            task=current_task,
            structured_summary=structured_summary,
        )
        append_memory_markdown(entry_md)

        logger.info(
            "memory: updated conversations_count=%d",
            len(memory.get("conversations", [])),
        )

        return {
            "thoughts": ["Memory updated with current interaction"],
            "context": state.context,  # Pass through existing context
        }
    except Exception as e:
        logger.exception("memory: update failed")
        return {
            "thoughts": [f"Error updating memory: {str(e)}"],
            "context": state.context,
        }


def extract_topics(text: str) -> list:
    """Extract relevant topics from text."""
    # This is a simple implementation - in a real system this would use NLP
    import re

    # Extract potential topics (words that might indicate topics)
    words = re.findall(r"\b\w+\b", text.lower())
    # Filter for words that might be topics (longer words, excluding common words)
    common_words = {
        "the",
        "and",
        "or",
        "but",
        "in",
        "on",
        "at",
        "to",
        "for",
        "of",
        "with",
        "by",
        "a",
        "an",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "have",
        "has",
        "had",
        "do",
        "does",
        "did",
        "will",
        "would",
        "could",
        "should",
        "may",
        "might",
        "must",
        "can",
        "this",
        "that",
        "these",
        "those",
        "i",
        "you",
        "he",
        "she",
        "it",
        "we",
        "they",
        "me",
        "him",
        "her",
        "us",
        "them",
    }

    topics = [word for word in set(words) if len(word) > 4 and word not in common_words]
    return topics[:10]  # Return top 10 topics
