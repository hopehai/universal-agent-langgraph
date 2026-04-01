"""Web Sub-Agent for the Universal Agent with LangGraph."""

from typing import Dict, Any, List
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
import asyncio
import re

from src.tools import web_search, web_fetch, extract_links, get_page_title
from .communication import communicator, Message, MessageType
from src.utils.logger import get_logger

logger = get_logger(__name__)


class WebSubAgent:
    def __init__(self):
        self.llm = ChatOpenAI(model="gpt-4-turbo-preview")
        self.available_tools = [web_search, web_fetch, extract_links, get_page_title]
        self.agent_name = "web_agent"

        # Register with the communicator
        communicator.register_agent(self.agent_name, self)

    async def execute_task(
        self, task: str, context: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """Execute web-related tasks."""
        logger.info("web_agent: execute_task start task='%s'", task)
        # First check if we need information from other agents
        enhanced_context = await self._gather_context_from_other_agents(task, context)

        task_lower = task.lower()

        if any(
            kw in task_lower
            for kw in [
                "search",
                "find",
                "google",
                "look up",
                "query",
                "搜索",
                "查找",
                "查一下",
                "新闻",
                "web",
                "网页",
            ]
        ):
            # Extract search query
            query = self._extract_search_query(task)
            if query:
                try:
                    logger.info("web_agent: web_search query='%s'", query)
                    results = web_search(query, max_results=3)
                    return {
                        "status": "completed",
                        "results": [
                            {
                                "operation": "web_search",
                                "query": query,
                                "search_results": results,
                                "context_used": enhanced_context,
                            }
                        ],
                        "summary": f"Searched for '{query}', found {len(results)} results",
                    }
                except Exception as e:
                    logger.exception("web_agent: web_search failed query='%s'", query)
                    return {
                        "status": "error",
                        "results": [
                            {"operation": "web_search", "query": query, "error": str(e)}
                        ],
                        "summary": f"Failed to search for '{query}'",
                    }

        elif any(
            kw in task_lower
            for kw in ["fetch", "get content", "retrieve", "download", "抓取", "获取", "打开"]
        ):
            # Extract URL
            url = self._extract_url(task)
            if url:
                try:
                    logger.info("web_agent: web_fetch url='%s'", url)
                    content = web_fetch(url)
                    return {
                        "status": "completed",
                        "results": [
                            {
                                "operation": "web_fetch",
                                "url": url,
                                "content_preview": content[:500]
                                + ("..." if len(content) > 500 else ""),
                                "content_length": len(content),
                                "context_used": enhanced_context,
                            }
                        ],
                        "summary": f"Fetched content from {url[:50]}...",
                    }
                except Exception as e:
                    logger.exception("web_agent: web_fetch failed url='%s'", url)
                    return {
                        "status": "error",
                        "results": [
                            {"operation": "web_fetch", "url": url, "error": str(e)}
                        ],
                        "summary": f"Failed to fetch content from {url}",
                    }

        elif any(
            kw in task_lower
            for kw in ["links", "all links", "hyperlink", "urls", "链接", "所有链接"]
        ):
            # Extract URL
            url = self._extract_url(task)
            if url:
                try:
                    logger.info("web_agent: extract_links url='%s'", url)
                    links = extract_links(url)
                    return {
                        "status": "completed",
                        "results": [
                            {
                                "operation": "extract_links",
                                "url": url,
                                "links_found": links[:10],  # Limit to first 10 links
                                "total_count": len(links),
                                "context_used": enhanced_context,
                            }
                        ],
                        "summary": f"Extracted {len(links)} links from {url[:50]}...",
                    }
                except Exception as e:
                    logger.exception("web_agent: extract_links failed url='%s'", url)
                    return {
                        "status": "error",
                        "results": [
                            {"operation": "extract_links", "url": url, "error": str(e)}
                        ],
                        "summary": f"Failed to extract links from {url}",
                    }

        elif any(
            kw in task_lower
            for kw in ["title", "page title", "website title", "标题", "网页标题"]
        ):
            # Extract URL
            url = self._extract_url(task)
            if url:
                try:
                    logger.info("web_agent: get_page_title url='%s'", url)
                    title = get_page_title(url)
                    return {
                        "status": "completed",
                        "results": [
                            {
                                "operation": "get_page_title",
                                "url": url,
                                "title": title,
                                "context_used": enhanced_context,
                            }
                        ],
                        "summary": f"Page title for {url[:50]}... is '{title}'",
                    }
                except Exception as e:
                    logger.exception("web_agent: get_page_title failed url='%s'", url)
                    return {
                        "status": "error",
                        "results": [
                            {"operation": "get_page_title", "url": url, "error": str(e)}
                        ],
                        "summary": f"Failed to get title for {url}",
                    }

        else:
            logger.info("web_agent: general branch for task='%s'", task)
            return {
                "status": "completed",
                "results": [
                    {
                        "operation": "web_general",
                        "task": task,
                        "message": "General web operation processed",
                        "context": enhanced_context,
                    }
                ],
                "summary": "Processed general web task",
            }

    def _extract_search_query(self, task: str) -> str:
        """Extract search query from task."""
        # Remove common search phrases
        search_phrases = [
            "search for",
            "find",
            "look up",
            "query",
            "google",
            "搜索",
            "查找",
            "查一下",
            "帮我",
            "请",
            "使用web",
            "使用 web",
            "web 搜索",
        ]
        query = task.lower()
        for phrase in search_phrases:
            query = query.replace(phrase, "").strip()
        # Remove leading/trailing punctuation
        query = query.strip(" :.,!?，。！？；：")
        return query if query else task

    def _extract_url(self, task: str) -> str:
        """Extract URL from task."""
        import re

        # Match URLs in the task
        url_pattern = r"https?://(?:[-\w.])+(?:\:[0-9]+)?(?:/(?:[\w/_.])*(?:\?(?:[\w&=%.])*)?(?:\#(?:[\w.])*)?)?"
        urls = re.findall(url_pattern, task, re.IGNORECASE)
        return urls[0] if urls else ""

    async def _gather_context_from_other_agents(
        self, task: str, context: Dict[str, Any] = None
    ) -> str:
        """Gather context from other agents if needed."""
        # Determine if we need additional context
        if any(kw in task.lower() for kw in ["code", "file", "project", "dependency"]):
            try:
                # Ask the file agent for project context
                file_context = await communicator.send_request_and_wait(
                    self.agent_name,
                    "file_agent",
                    {"request": "get_project_structure", "original_task": task},
                )

                if file_context and file_context.get("status") != "error":
                    return f"Project context: {file_context}"
            except Exception as e:
                logger.exception("web_agent: context request failed")

        return "No additional context retrieved"

    def receive_message(self, message: Message) -> Dict[str, Any]:
        """Receive and process messages from other agents."""
        if message.message_type == MessageType.REQUEST:
            request_type = message.content.get("request", "")

            if request_type in ["search_web", "fetch_url", "get_page_info"]:
                query_or_url = message.content.get("query") or message.content.get(
                    "url"
                )
                if query_or_url:
                    try:
                        if request_type == "search_web":
                            results = web_search(query_or_url, max_results=2)
                            return {
                                "status": "success",
                                "search_results": results,
                                "message": f"Web search for {query_or_url} completed",
                            }
                        elif request_type == "fetch_url":
                            content = web_fetch(query_or_url)
                            return {
                                "status": "success",
                                "content": content[:500] + "...",
                                "message": f"Content fetch from {query_or_url} completed",
                            }
                    except Exception as e:
                        return {"status": "error", "error": str(e)}

        return {"status": "received", "message": "Message processed"}
