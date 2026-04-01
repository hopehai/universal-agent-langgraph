"""Skill parser for the Universal Agent with LangGraph."""

import re
import yaml
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from src.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class SkillRule:
    """Represents a single skill rule parsed from a skill.md file."""

    name: str
    description: str
    trigger: str  # Pattern to match against user input
    action: str  # Action to execute (e.g., "call_agent", "execute_command", etc.)
    parameters: Dict[str, Any]  # Parameters for the action
    priority: int = 0  # Higher priority means it matches first


class SkillParser:
    """Parses skill.md files and converts them to executable rules."""

    def __init__(self):
        self.skill_rules: List[SkillRule] = []

    def parse_skill_file(self, file_path: str) -> List[SkillRule]:
        """Parse a skill.md file and extract skill rules."""
        logger.info("skill_parser: parsing file=%s", file_path)
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"Skill file does not exist: {file_path}")

        # Skills may come from mixed encodings depending on source.
        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            try:
                content = path.read_text(encoding="utf-8-sig")
            except UnicodeDecodeError:
                content = path.read_text(encoding="gb18030")

        rules = self._extract_rules_from_md(content)

        # Add the rules to our registry
        self.skill_rules.extend(rules)
        logger.info("skill_parser: parsed rules=%d file=%s", len(rules), file_path)

        return rules

    def _extract_rules_from_md(self, content: str) -> List[SkillRule]:
        """Extract skill rules from markdown content."""
        rules = []

        # Look for YAML frontmatter or skill sections in the MD file
        yaml_match = re.search(r"---\s*\n(.*?)\n---", content, re.DOTALL)
        if yaml_match:
            try:
                yaml_data = yaml.safe_load(yaml_match.group(1))
                if isinstance(yaml_data, list):
                    for skill_data in yaml_data:
                        rule = self._convert_skill_data_to_rule(skill_data)
                        if rule:
                            rules.append(rule)
            except yaml.YAMLError:
                logger.warning("skill_parser: invalid yaml frontmatter")
                pass  # Continue with alternative parsing

        # Alternative: Look for h2 headings that might represent skills
        # Format: ## Skill Name\nDescription\nTrigger: pattern\nAction: command\nParams: {...}
        h2_pattern = r"##\s+(.+?)\n(.*?)(?=##\s+|\Z)"
        for match in re.finditer(h2_pattern, content, re.DOTALL):
            skill_name = match.group(1).strip()
            skill_body = match.group(2).strip()

            # Extract fields from the skill body
            trigger_match = re.search(r"Trigger:\s*(.+)", skill_body)
            action_match = re.search(r"Action:\s*(\w+)", skill_body)
            description_match = re.search(
                r"Description:\s*(.+?)(?=\n\S|$)", skill_body, re.DOTALL
            )

            if trigger_match and action_match:
                trigger = trigger_match.group(1).strip()
                action = action_match.group(1).strip()

                # Extract parameters if present
                params_match = re.search(
                    r"Parameters?:\s*\{(.+?)\}", skill_body, re.DOTALL
                )
                parameters = {}
                if params_match:
                    try:
                        param_str = "{" + params_match.group(1) + "}"
                        parameters = yaml.safe_load(param_str) or {}
                    except yaml.YAMLError:
                        # If YAML fails, try to parse as simple key-value pairs
                        param_section = params_match.group(1)
                        for param_line in param_section.split("\n"):
                            if ":" in param_line:
                                key, value = param_line.split(":", 1)
                                parameters[key.strip()] = value.strip()

                description = (
                    description_match.group(1).strip()
                    if description_match
                    else f"Skill for: {trigger}"
                )

                rule = SkillRule(
                    name=skill_name,
                    description=description,
                    trigger=trigger,
                    action=action,
                    parameters=parameters,
                )
                rules.append(rule)

        return rules

    def _convert_skill_data_to_rule(
        self, skill_data: Dict[str, Any]
    ) -> Optional[SkillRule]:
        """Convert a parsed skill data dict to a SkillRule."""
        if not isinstance(skill_data, dict):
            return None

        name = skill_data.get("name", "")
        if not name:
            return None

        description = skill_data.get("description", f"Skill for: {name}")
        trigger = skill_data.get("trigger", "")
        action = skill_data.get("action", "")
        parameters = skill_data.get("parameters", {})
        priority = skill_data.get("priority", 0)

        if not trigger or not action:
            return None

        return SkillRule(
            name=name,
            description=description,
            trigger=trigger,
            action=action,
            parameters=parameters,
            priority=priority,
        )

    def parse_multiple_skill_files(self, file_paths: List[str]) -> List[SkillRule]:
        """Parse multiple skill files and return combined rules."""
        logger.info("skill_parser: parsing multiple files count=%d", len(file_paths))
        all_rules = []
        for file_path in file_paths:
            try:
                rules = self.parse_skill_file(file_path)
                all_rules.extend(rules)
            except (UnicodeDecodeError, OSError, FileNotFoundError):
                logger.exception("skill_parser: failed parsing file=%s", file_path)
                # Skip unreadable files so one bad file does not break routing.
                continue

        # Sort rules by priority (highest first)
        all_rules.sort(key=lambda rule: rule.priority, reverse=True)
        logger.info("skill_parser: total parsed rules=%d", len(all_rules))

        return all_rules
