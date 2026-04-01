# Universal Agent with LangGraph - Usage Guide

## Overview

The Universal Agent with LangGraph is a modern implementation using the LangGraph framework, inspired by Claude Code's architecture. This implementation leverages stateful agents with complex workflows for superior task management and reasoning.

## Prerequisites

- Python 3.9 or higher
- [uv](https://github.com/astral-sh/uv) package manager
- OpenAI API key (or compatible API endpoint)

## Installation

1. Install uv (if not already installed):
   ```bash
   pip install uv
   ```

2. Install dependencies:
   ```bash
   uv sync
   ```

3. Create a `.env` file with your API configuration:
   ```bash
   cp .env.example .env
   # Edit .env and add your OpenAI API key and other settings
   ```

## Configuration

The agent can be configured using environment variables in the `.env` file:

### Required Variables
- `OPENAI_API_KEY`: Your OpenAI API key

### Optional Variables
- `OPENAI_BASE_URL`: API endpoint URL (default: https://api.openai.com/v1)
  - For custom endpoints (local models, proxies, Azure, etc.)
  - Examples:
    - Local inference: `http://localhost:8080/v1`
    - Proxy endpoint: `https://your-proxy.com/v1`
    - Azure OpenAI: `https://your-resource.openai.azure.com/openai/deployments/your-deployment`

- `OPENAI_MODEL`: Model to use (default: gpt-4-turbo-preview)
- `OPENAI_TEMPERATURE`: Creativity level (default: 0.7)
- `MAX_FILE_SIZE`: Maximum file size to read (default: 1048576 bytes)
- `SESSION_DIR`: Directory for session storage (default: ./sessions)
- `SKILLS_DIR`: Directory for skills files (default: ./skills)

## Running the Agent

```bash
# Run the universal agent with LangGraph
uv run python -m src.main
```

## Skills Framework

The agent supports custom skills defined in Markdown files. Create `.md` files in the skills directory with the following format:

```markdown
## Skill Name
Description: What the skill does
Trigger: pattern|to|match
Action: call_agent|execute_command|read_file|write_file|run_script
Parameters:
  agent: code|file|web|task  # for call_agent action
  task: "Task description with {{user_input}} placeholders"
Priority: number  # Optional, higher numbers execute first
```

### Skill Actions

1. **call_agent**: Calls a sub-agent with parameters
   - Parameters: `agent` (code/file/web/task), `task`

2. **execute_command**: Runs a shell command
   - Parameters: `command`

3. **read_file**: Reads a file
   - Parameters: `file_path`

4. **write_file**: Writes content to a file
   - Parameters: `file_path`, `content`

5. **run_script**: Executes an external script
   - Parameters: `script_path`, `args`

### Example Skill

```markdown
## Code Analysis Skill
Description: Analyze Python code files in the current directory
Trigger: analyze code|examine source files|check python files
Action: call_agent
Parameters:
  agent: code
  task: "Analyze all Python files in the current directory and provide a summary of their structure"
Priority: 5
```

Skills are automatically loaded from:
- Files named `*skill*.md` anywhere in the project
- Files in the `skills/` directory
- Subdirectories under `skills/`

## Architecture Concepts

### LangGraph Components

1. **Nodes**: Individual processing units that perform specific tasks
   - Router Node: Analyzes user input and decides which tools or skills to use
   - Planning Node: Creates step-by-step plans for complex tasks
   - Tool/Delegation Node: Executes selected tools or sub-agents
   - Response Node: Generates final response based on results

2. **Edges**: Connections between nodes that define workflow flow

3. **State**: Persistent data structure that carries information between nodes
   - Messages: Conversation history
   - Tool Results: Output from executed tools
   - Skill Results: Output from executed skills
   - Internal Thoughts: Reasoning traces
   - Task Information: Current objectives

### State Management

The agent maintains a rich state that includes:
- Conversation history with the user
- Results from tool executions
- Results from skill executions
- Internal reasoning steps
- Task completion status
- Context information

## Capabilities

### Code Assistance
- Generate and modify Python code
- Analyze existing code structures
- Create function stubs and tests
- Format Python code using Black

### File Operations
- Read files with safety checks
- Write files with optional backup
- List directories
- Search for files by pattern

### Web Services
- Search the web (placeholder implementation)
- Fetch content from URLs
- Extract titles and links from web pages

### System Commands
- Execute bash commands safely
- Prevent dangerous operations
- Time-bound execution

### Task Management
- Create and manage tasks
- Set priorities and deadlines
- Track completion status
- Get task summaries

## Example Interactions

### Code Generation
```
Generate a Python function that calculates factorial
```

### File Operations
```
Read the file ./data/input.txt
```

### Web Search
```
Search for information about Python async programming
```

### Task Management
```
Create a task to finish the project by Friday
```

### Using Skills
```
Analyze code in the src directory
```

## Security Features

- File size limits (1MB by default)
- Path sanitization to prevent directory traversal
- Command validation to prevent dangerous operations
- Timeout limits for command execution
- Safe URL validation
- Skill execution sandboxing

## Benefits of LangGraph Implementation

1. **State Management**: Rich, persistent state between interactions
2. **Complex Workflows**: Ability to handle multi-step processes
3. **Error Recovery**: Better handling of failures in tool execution
4. **Modularity**: Easy to extend with new nodes and functionality
5. **Traceability**: Complete trace of reasoning and tool usage
6. **Skills Framework**: Dynamic extension via Markdown skill files