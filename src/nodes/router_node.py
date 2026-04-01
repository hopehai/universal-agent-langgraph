"""Router node for the Universal Agent with LangGraph."""

import asyncio
import json
import os
import re
from pathlib import Path
from typing import Dict, Any, List
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from src.states.agent_state import AgentState
from src.utils.logger import get_logger
from src.utils.agent_memory import build_memory_context

# Ensure .env values are available during module import.
load_dotenv()

# Initialize LLM with configurable base URL
api_base = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
llm = ChatOpenAI(
    model=os.getenv("OPENAI_MODEL", "gpt-4-turbo-preview"),
    temperature=float(os.getenv("OPENAI_TEMPERATURE", "0.7")),
    base_url=api_base,
)

# Import skill components
from src.skills import SkillParser, SkillRegistry, SkillExecutor

logger = get_logger(__name__)

_DEFAULT_CATEGORY_DESCRIPTIONS = {
    "code": "Code-related tasks like coding, debugging, refactoring, algorithms, and programming analysis.",
    "file": "File operations like read/write/search/list files and directories.",
    "web": "Web tasks like search, fetch URLs, read pages, links, and online news lookup.",
    "task": "Task management like todo creation, scheduling, reminders, and progress updates.",
    "general": "Requests that do not clearly match the above categories.",
}


def _load_category_descriptions() -> Dict[str, str]:
    """Load router category descriptions from config file with safe defaults."""
    config_path = Path(__file__).with_name("router_config.json")
    try:
        if not config_path.exists():
            return _DEFAULT_CATEGORY_DESCRIPTIONS
        data = json.loads(config_path.read_text(encoding="utf-8"))
        category_map = data.get("category_descriptions", {})
        if not isinstance(category_map, dict):
            return _DEFAULT_CATEGORY_DESCRIPTIONS

        merged = dict(_DEFAULT_CATEGORY_DESCRIPTIONS)
        for key, value in category_map.items():
            if isinstance(key, str) and isinstance(value, str):
                merged[key] = value
        return merged
    except Exception:
        logger.exception("router: failed to load router_config.json, using defaults")
        return _DEFAULT_CATEGORY_DESCRIPTIONS


CATEGORY_DESCRIPTIONS = _load_category_descriptions()


def _build_node_catalog_text() -> str:
    """Render category descriptions into prompt text."""
    return "\n".join(
        f"{category}: {description}"
        for category, description in CATEGORY_DESCRIPTIONS.items()
    )


async def _llm_route_category_by_node_desc(user_input: str, memory_context: str = "") -> str:
    """Route request by semantic matching against node descriptions."""
    node_catalog = _build_node_catalog_text()

    prompt = (
        "You are a routing classifier. Match user intent to one category by semantic meaning. "
        "Return exactly one line in this format: CATEGORY:<code|file|web|task|general>."
    )
    messages = [
        SystemMessage(content=prompt),
        HumanMessage(
            content=(
                f"User input:\n{user_input}\n\n"
                f"Node categories:\n{node_catalog}\n\n"
                f"Memory context:\n{memory_context or '(none)'}"
            )
        ),
    ]

    try:
        response = await llm.ainvoke(messages)
        content = str(getattr(response, "content", "")).strip().lower()
        match = re.search(
            r"category\s*:\s*(code|file|web|task|general)", content, re.IGNORECASE
        )
        if not match:
            logger.info(
                "router: semantic category matcher unparsable output='%s'", content
            )
            return "general"

        category = match.group(1).lower()
        logger.info("router: semantic category=%s", category)
        return category
    except Exception:
        logger.exception("router: semantic category matching failed")
        return "general"


async def _llm_match_skill_by_name_desc(
    user_input: str, rules: List[Any], memory_context: str = ""
) -> List[Any]:
    """Use LLM semantic matching over skill name/description and return matched rules."""
    if not rules:
        return []

    skill_catalog = []
    for idx, rule in enumerate(rules, start=1):
        skill_catalog.append(
            f"{idx}. name: {rule.name}\n"
            f"   description: {rule.description}\n"
            f"   trigger: {rule.trigger}\n"
            f"   action: {rule.action}"
        )

    prompt = (
        "You are a skill matcher. Decide whether the user input should trigger one "
        "skill based on semantic relevance to skill name and description. "
        "Return exactly one line in this format: MATCH:<index> or MATCH:0. "
        "Use MATCH:0 when no skill clearly matches."
    )
    messages = [
        SystemMessage(content=prompt),
        HumanMessage(
            content=(
                f"User input:\n{user_input}\n\n"
                f"Skills:\n" + "\n".join(skill_catalog) + "\n\n"
                + f"Memory context:\n{memory_context or '(none)'}"
            )
        ),
    ]

    try:
        response = await llm.ainvoke(messages)
        content = str(getattr(response, "content", "")).strip()
        match = re.search(r"MATCH\s*:\s*(\d+)", content, re.IGNORECASE)
        if not match:
            logger.info("router: llm skill matcher produced unparsable output='%s'", content)
            return []

        selected_idx = int(match.group(1))
        if selected_idx <= 0:
            logger.info("router: llm skill matcher selected no skill")
            return []

        zero_based = selected_idx - 1
        if zero_based >= len(rules):
            logger.info(
                "router: llm skill matcher index out of range idx=%s rules=%s",
                selected_idx,
                len(rules),
            )
            return []

        selected_rule = rules[zero_based]
        logger.info(
            "router: llm matched skill name=%s action=%s",
            selected_rule.name,
            selected_rule.action,
        )
        return [selected_rule]
    except Exception:
        logger.exception("router: llm semantic skill matching failed")
        return []


def _normalize_user_input(raw_message: Any, fallback: str) -> str:
    """Normalize message payloads (HumanMessage/dict/str) to plain text."""
    if hasattr(raw_message, "content"):
        content = getattr(raw_message, "content", "")
        return str(content or fallback)
    if isinstance(raw_message, dict):
        return str(raw_message.get("content") or fallback)
    if isinstance(raw_message, str):
        return raw_message
    return str(fallback)


async def route_message(state: AgentState) -> Dict[str, Any]:
    """Route the user message to appropriate sub-agents or skills based on content analysis."""

    # Get the latest user message
    messages = state.messages
    user_message = messages[-1] if messages else {"content": state.current_task}
    user_input = _normalize_user_input(user_message, state.current_task)
    memory_context = build_memory_context()
    logger.info("router: received input='%s'", user_input)

    # Initialize skill components
    skill_parser = SkillParser()
    skill_registry = SkillRegistry()
    skill_executor = SkillExecutor()

    # Load skills from skill.md files if they exist
    import os

    skill_files = []
    for root, dirs, files in os.walk("."):
        for file in files:
            file_lower = file.lower()
            # Parse only markdown-based skill definitions.
            if file_lower.endswith("skill.md") or (
                "skills" in root.lower() and file_lower.endswith(".md")
            ):
                skill_files.append(os.path.join(root, file))

    if skill_files:
        try:
            all_rules = skill_parser.parse_multiple_skill_files(skill_files)
            skill_registry.register_skills(all_rules)
            logger.info("router: loaded skill rules count=%d", len(all_rules))

            # Prefer semantic matching from skill name/description using LLM.
            # If LLM does not select one, fall back to existing trigger-based matching.
            matched_rules = await _llm_match_skill_by_name_desc(
                user_input, all_rules, memory_context=memory_context
            )
            if matched_rules:
                skill_results = []
                for rule in matched_rules:
                    skill_results.append(await skill_executor.execute_skill(rule, user_input))
            else:
                skill_results = await skill_executor.execute_matching_skills(
                    user_input, skill_registry
                )

            if skill_results:
                logger.info("router: matched skills count=%d", len(skill_results))
                # If skill execution produced results, return them instead of routing normally
                return {
                    "task_type": "skill_execution",
                    "needs_human": False,
                    "category": "skill",
                    "thoughts": [f"Executed {len(skill_results)} matching skills"],
                    "current_task": user_input,
                    "skill_results": skill_results,
                    "context": {
                        **(state.context or {}),
                        "memory_context": memory_context,
                    },
                }
        except Exception as e:
            logger.exception("router: error processing skills")

    # Route category by LLM semantic matching against node descriptions.
    category = await _llm_route_category_by_node_desc(
        user_input, memory_context=memory_context
    )
    logger.info("router: semantic matched category=%s", category)

    try:
        content_lower = user_input.lower()

        # category is already selected by semantic matching against node descriptions.

        # Determine complexity based on message length and keywords
        if len(content_lower.split()) > 20 or any(
            kw in content_lower
            for kw in [
                "complex",
                "multiple",
                "several",
                "detailed",
                "step by step",
                "break down",
            ]
        ):
            task_complexity = "complex"
        else:
            task_complexity = "simple"

        # Determine if human feedback is needed
        needs_human = any(
            kw in content_lower
            for kw in ["confirm", "check", "review", "verify", "approve", "ask me"]
        )

        thoughts = [
            f"Routing to {category} sub-agent based on request content",
            f"Task complexity: {task_complexity}",
        ]

        routing_decision = {
            "task_type": "complex" if task_complexity == "complex" else "simple",
            "needs_human": needs_human,
            "category": category,
            "thoughts": thoughts,
            "current_task": user_input,
            "context": {
                **(state.context or {}),
                "memory_context": memory_context,
            },
        }

        logger.info(
            "router: final category=%s task_type=%s needs_human=%s",
            routing_decision["category"],
            routing_decision["task_type"],
            routing_decision["needs_human"],
        )

        return routing_decision

    except Exception as e:
        logger.exception("router: semantic routing fallback")
        return {
            "task_type": "simple",
            "needs_human": False,
            "category": category,
            "thoughts": [
                f"Error in LLM routing assist: {str(e)}",
                f"Fallback keyword routing selected category: {category}",
            ],
            "current_task": user_input,
        }
