@echo off
echo Installing Universal Agent with LangGraph...

REM Check if uv is installed
pip show uv >nul 2>&1
if %errorlevel% neq 0 (
    echo uv is not installed. Installing...
    pip install uv
)

REM Sync dependencies
echo Installing dependencies...
uv sync

REM Create .env file if it doesn't exist
if not exist .env (
    echo Creating .env file...
    echo # Add your OpenAI API key here > .env
    echo OPENAI_API_KEY=your-api-key-here >> .env
    echo Please update .env with your actual OpenAI API key
)

echo Installation complete!
echo To run the agent: uv run python -m src.main
pause