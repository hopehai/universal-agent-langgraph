---
# Example Skills for Universal Agent

These are sample skills that demonstrate the skill system capabilities.
---

## Code Analysis Skill
Description: Analyze Python code files in the current directory
Trigger: analyze code|examine source files|check python files
Action: call_agent
Parameters:
  agent: code
  task: "Analyze all Python files in the current directory and provide a summary of their structure"

## File Search Skill
Description: Search for specific types of files
Trigger: find all|search for files|look for .* files
Action: call_agent
Parameters:
  agent: file
  task: "List all files matching the pattern described by the user"

## Web Search Skill
Description: Search the web for information
Trigger: search web|find information about|look up
Action: call_agent
Parameters:
  agent: web
  task: "Search the web for information related to the user's query"

## Task Creation Skill
Description: Create a new task based on user request
Trigger: create task|add to todo|remember to
Action: call_agent
Parameters:
  agent: task
  task: "Create a task based on the user's request: {{user_input}}"

## File Reading Skill
Description: Read a specific file
Trigger: read file|show content of|display
Action: call_agent
Parameters:
  agent: file
  task: "Read the file mentioned in the user's request"

## Project Analysis Skill
Description: Get a complete overview of the project
Trigger: analyze project|project overview|show structure
Action: call_agent
Parameters:
  agent: file
  task: "Provide a complete analysis of the project structure in the current directory"