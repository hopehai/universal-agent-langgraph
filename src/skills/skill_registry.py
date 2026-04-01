"""Skill registry for the Universal Agent with LangGraph."""

from typing import Dict, List, Optional
from .skill_parser import SkillRule
import re
from src.utils.logger import get_logger

logger = get_logger(__name__)


class SkillRegistry:
    """Registry to store and lookup skills."""

    def __init__(self):
        self.skills: List[SkillRule] = []
        self.triggers: Dict[str, List[SkillRule]] = {}  # Maps trigger patterns to rules

    def register_skills(self, rules: List[SkillRule]) -> None:
        """Register multiple skills."""
        self.skills.extend(rules)
        self._index_skills_by_trigger()
        logger.info("skill_registry: registered skills count=%d", len(rules))

    def register_skill(self, rule: SkillRule) -> None:
        """Register a single skill."""
        self.skills.append(rule)
        self._index_skills_by_trigger()
        logger.info("skill_registry: registered skill name=%s", rule.name)

    def _index_skills_by_trigger(self) -> None:
        """Index skills by trigger patterns for efficient lookup."""
        self.triggers = {}
        for rule in self.skills:
            if rule.trigger not in self.triggers:
                self.triggers[rule.trigger] = []
            self.triggers[rule.trigger].append(rule)

    def find_matching_skills(self, user_input: str) -> List[SkillRule]:
        """Find skills that match the user input."""
        logger.info("skill_registry: finding matches for input='%s'", user_input)
        matching_skills = []

        for rule in self.skills:
            # Try exact match first
            if rule.trigger.lower() in user_input.lower():
                matching_skills.append(rule)
            # Try regex pattern match
            else:
                try:
                    if re.search(rule.trigger, user_input, re.IGNORECASE):
                        matching_skills.append(rule)
                except re.error:
                    logger.warning(
                        "skill_registry: invalid regex trigger for skill=%s trigger=%s",
                        rule.name,
                        rule.trigger,
                    )
                    # If trigger is not a valid regex, skip regex matching
                    continue

        # Sort by priority
        matching_skills.sort(key=lambda rule: rule.priority, reverse=True)
        logger.info("skill_registry: matched skills count=%d", len(matching_skills))
        return matching_skills

    def get_skill_by_name(self, name: str) -> Optional[SkillRule]:
        """Get a skill by its name."""
        for rule in self.skills:
            if rule.name.lower() == name.lower():
                return rule
        return None

    def get_skills_by_action(self, action: str) -> List[SkillRule]:
        """Get all skills that perform a specific action."""
        return [rule for rule in self.skills if rule.action.lower() == action.lower()]

    def get_all_skills(self) -> List[SkillRule]:
        """Get all registered skills."""
        return self.skills[:]

    def clear_skills(self) -> None:
        """Clear all registered skills."""
        self.skills = []
        self.triggers = {}
