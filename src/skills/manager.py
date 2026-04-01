"""Skills manager for the Universal Agent with LangGraph."""

import asyncio
import os
from pathlib import Path
from typing import List, Dict, Any
from .skill_parser import SkillParser
from .skill_registry import SkillRegistry
from .skill_executor import SkillExecutor


class SkillsManager:
    """Manager for handling skill files and their execution."""

    def __init__(self, skills_directory: str = "./skills"):
        self.skills_directory = Path(skills_directory)
        self.skills_directory.mkdir(exist_ok=True)

        self.parser = SkillParser()
        self.registry = SkillRegistry()
        self.executor = SkillExecutor()

        # Load existing skills
        self.load_all_skills()

    def load_all_skills(self) -> None:
        """Load all skill files from the skills directory."""
        skill_files = list(self.skills_directory.glob("**/*skill*.md"))

        # Also look for skills in the root and other common directories
        for root, dirs, files in os.walk("."):
            for file in files:
                if "skill" in file.lower() and file.endswith((".md", ".txt")):
                    skill_files.append(Path(root) / file)

        if skill_files:
            rules = self.parser.parse_multiple_skill_files(
                [str(f) for f in skill_files]
            )
            self.registry.register_skills(rules)

    def add_skill_file(self, file_path: str) -> bool:
        """Add a new skill file."""
        try:
            rules = self.parser.parse_skill_file(file_path)
            self.registry.register_skills(rules)
            return True
        except Exception as e:
            print(f"Error adding skill file {file_path}: {e}")
            return False

    def execute_matching_skills(self, user_input: str) -> List[Dict[str, Any]]:
        """Execute all skills that match the user input."""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        try:
            results = loop.run_until_complete(
                self.executor.execute_matching_skills(user_input, self.registry)
            )
            return results
        finally:
            loop.close()

    def get_all_skills(self) -> List[Dict[str, Any]]:
        """Get all registered skills as dictionaries."""
        skills = self.registry.get_all_skills()
        return [skill.__dict__ for skill in skills]

    def find_skills_by_trigger(self, trigger_keyword: str) -> List[Dict[str, Any]]:
        """Find skills that match a specific trigger keyword."""
        matching_skills = []
        for skill in self.registry.get_all_skills():
            if trigger_keyword.lower() in skill.trigger.lower():
                matching_skills.append(skill.__dict__)
        return matching_skills

    def create_skill_template(
        self, name: str, trigger: str, action: str, agent: str = None
    ) -> str:
        """Create a basic skill template."""
        template = f"""## {name}
Description: {name} skill
Trigger: {trigger}
Action: call_agent
Parameters:
  agent: {agent or "code"}
  task: "{{{{user_input}}}}"
"""
        return template

    def save_skill_to_file(self, skill_content: str, file_name: str = None) -> bool:
        """Save a skill to a file."""
        if not file_name:
            file_name = f"skill_{len(self.get_all_skills()) + 1}.md"

        file_path = self.skills_directory / file_name

        try:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write("---\nskills:\n---\n\n")
                f.write(skill_content)
            return True
        except Exception as e:
            print(f"Error saving skill to file {file_path}: {e}")
            return False

    def reload_skills(self) -> None:
        """Reload all skills from files."""
        self.registry.clear_skills()
        self.load_all_skills()
