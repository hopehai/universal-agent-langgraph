"""Web tools for the Universal Agent with LangGraph."""

import os
import requests
from typing import Dict, List, Optional
from bs4 import BeautifulSoup
import urllib.parse
from src.utils.logger import get_logger

logger = get_logger(__name__)


def web_search(query: str, max_results: int = 5) -> List[Dict[str, str]]:
    """Search the web using a configurable engine.

    Supported engines via WEB_SEARCH_ENGINE:
    - duckduckgo (default)
    - mock
    """
    engine = os.getenv("WEB_SEARCH_ENGINE", "duckduckgo").strip().lower()
    logger.info("web_tools: web_search engine=%s query='%s'", engine, query)

    if engine == "duckduckgo":
        return _duckduckgo_search(query, max_results)

    if engine == "mock":
        return _mock_search(query, max_results)

    return [
        {
            "title": f"Unsupported WEB_SEARCH_ENGINE '{engine}'",
            "url": "",
            "snippet": "Set WEB_SEARCH_ENGINE to 'duckduckgo' or 'mock'.",
        }
    ]


def _mock_search(query: str, max_results: int = 5) -> List[Dict[str, str]]:
    """Fallback mock search for offline/debug usage."""
    return [
        {
            "title": f"Placeholder result for '{query}'",
            "url": "https://example.com",
            "snippet": "Mock search result. Set WEB_SEARCH_ENGINE=duckduckgo for real search.",
        }
        for _ in range(max_results)
    ]


def _duckduckgo_search(query: str, max_results: int = 5) -> List[Dict[str, str]]:
    """Search the web using DuckDuckGo HTML results page."""
    search_url = "https://duckduckgo.com/html/"
    params = {"q": query}
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept-Language": "en-US,en;q=0.9",
    }

    try:
        response = requests.get(
            search_url,
            params=params,
            headers=headers,
            timeout=12,
        )
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")
        items: List[Dict[str, str]] = []

        # DuckDuckGo HTML endpoint renders results as links with class "result__a"
        for link in soup.select("a.result__a"):
            title = link.get_text(strip=True)
            href = link.get("href", "")
            if not href or not title:
                continue

            # Result container may include a snippet nearby.
            container = link.find_parent(class_="result")
            snippet = ""
            if container:
                snippet_node = container.select_one(".result__snippet")
                if snippet_node:
                    snippet = snippet_node.get_text(" ", strip=True)

            items.append({"title": title, "url": href, "snippet": snippet})

            if len(items) >= max_results:
                break

        if items:
            logger.info("web_tools: duckduckgo results_count=%d", len(items))
            return items

        return [
            {
                "title": f"No results found for '{query}'",
                "url": "",
                "snippet": "DuckDuckGo returned no parsable results.",
            }
        ]

    except Exception as e:
        logger.exception("web_tools: duckduckgo search failed")
        return [
            {
                "title": f"Search error for '{query}'",
                "url": "",
                "snippet": f"DuckDuckGo search failed: {str(e)}",
            }
        ]


def web_fetch(url: str) -> str:
    """Fetch content from a URL."""
    logger.info("web_tools: web_fetch url='%s'", url)
    try:
        response = requests.get(
            url,
            timeout=10,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            },
        )

        if response.status_code == 200:
            # Try to extract meaningful content from HTML
            soup = BeautifulSoup(response.text, "html.parser")

            # Remove script and style elements
            for script in soup(["script", "style"]):
                script.decompose()

            # Get text content
            text = soup.get_text()

            # Clean up text
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            text = " ".join(chunk for chunk in chunks if chunk)

            return text[:2000]  # Limit to 2000 characters
        else:
            return f"Error: Received status code {response.status_code} from {url}"

    except requests.exceptions.RequestException as e:
        return f"Error fetching URL {url}: {str(e)}"
    except Exception as e:
        return f"Unexpected error fetching URL {url}: {str(e)}"


def extract_links(url: str) -> List[str]:
    """Extract all links from a webpage."""
    logger.info("web_tools: extract_links url='%s'", url)
    try:
        response = requests.get(url, timeout=10)

        if response.status_code == 200:
            soup = BeautifulSoup(response.text, "html.parser")
            links = []

            for link in soup.find_all("a", href=True):
                href = link["href"]
                # Convert relative URLs to absolute
                full_url = urllib.parse.urljoin(url, href)
                links.append(full_url)

            return links
        else:
            return [f"Error: Received status code {response.status_code} from {url}"]

    except Exception as e:
        return [f"Error extracting links from {url}: {str(e)}"]


def get_page_title(url: str) -> str:
    """Get the title of a webpage."""
    logger.info("web_tools: get_page_title url='%s'", url)
    try:
        response = requests.get(url, timeout=10)

        if response.status_code == 200:
            soup = BeautifulSoup(response.text, "html.parser")
            title_tag = soup.find("title")

            if title_tag:
                return title_tag.get_text().strip()
            else:
                return "No title found"
        else:
            return f"Error: Received status code {response.status_code} from {url}"

    except Exception as e:
        return f"Error getting title for {url}: {str(e)}"
