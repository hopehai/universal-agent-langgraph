# Universal Agent - LangGraph Version

A modern universal agent framework built with LangGraph architecture, inspired by Claude Code design principles.

## Features

- **LangGraph Architecture**: Stateful agents with complex workflows
- **Multi-domain Support**: Code, file system, web, system commands
- **Interactive Mode**: Conversational interface
- **Tool Integration**: LangChain-compatible tools
- **State Management**: Rich state management with LangGraph
- **Modular Design**: Nodes, edges, and states clearly separated
- **Skills Framework**: Support for custom skill definitions in Markdown
- **Configurable API**: Support for custom OpenAI API base URL

## Installation

```bash
uv sync  # Install dependencies
```

## Configuration

Create a `.env` file with your API configuration:

```
OPENAI_API_KEY=your-api-key-here
OPENAI_BASE_URL=https://api.openai.com/v1  # Optional: for custom endpoints
OPENAI_MODEL=gpt-4-turbo-preview
```

### API Configuration Options

- `OPENAI_API_KEY`: Your OpenAI API key (required)
- `OPENAI_BASE_URL`: API endpoint URL (optional, defaults to https://api.openai.com/v1)
- `OPENAI_MODEL`: Model to use (optional, defaults to gpt-4-turbo-preview)
- `OPENAI_TEMPERATURE`: Creativity level (optional, defaults to 0.7)

### Web Search Configuration

- `WEB_SEARCH_ENGINE`: Web search provider (optional, defaults to `duckduckgo`)
  - Supported values: `duckduckgo`, `mock`
  - `duckduckgo`: Real web search via DuckDuckGo HTML endpoint
  - `mock`: Placeholder results for offline/debug

For custom endpoints (like local models or proxies), you can set OPENAI_BASE_URL to:
- Local inference server: `http://localhost:8080/v1`
- Proxy endpoint: `https://your-proxy.com/v1`
- Azure OpenAI: `https://your-resource.openai.azure.com/openai/deployments/your-deployment`

## Usage

```bash
# Run the universal agent
uv run python -m src.main
```

## Skills Framework

The agent supports custom skills defined in Markdown files. Create `.md` files in the `skills/` directory with the following format:

```markdown
## Skill Name
Description: What the skill does
Trigger: pattern|to|match
Action: call_agent|execute_command|read_file|write_file|run_script
Parameters:
  agent: code|file|web|task  # for call_agent action
  task: "Task description with {{user_input}} placeholders"
```

Example skill file (`skills/code_skills.md`):
```markdown
## Code Analysis Skill
Description: Analyze Python code files in the current directory
Trigger: analyze code|examine source files|check python files
Action: call_agent
Parameters:
  agent: code
  task: "Analyze all Python files in the current directory and provide a summary of their structure"
```

## Architecture

The framework uses LangGraph with:

- **Nodes**: Individual processing units
- **Edges**: State transitions between nodes
- **States**: Persistent state management
- **Tools**: LangChain-compatible tools
- **Skills**: Markdown-defined custom behaviors
- **Sub-agents**: Specialized agents for different domains