"""Tools for Workflow Profiler agent - web search and document extraction."""

import os
from pathlib import Path
from typing import Optional

from langchain_core.tools import tool
from langchain_community.tools.tavily_search import TavilySearchResults

from .models import Evidence, Material
from .config import TAVILY_API_KEY, SOURCE_RELIABILITY


# =============================================================================
# PDF EXTRACTION
# =============================================================================

def extract_pdf_text(pdf_path: str | Path, max_pages: Optional[int] = None) -> str:
    """
    Extract text content from a PDF file.

    Args:
        pdf_path: Path to PDF file
        max_pages: Maximum number of pages to extract (None = all)

    Returns:
        Extracted text content
    """
    try:
        import fitz  # PyMuPDF
    except ImportError:
        return "[Error: PyMuPDF not installed. Run: pip install pymupdf]"

    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        return f"[Error: PDF file not found: {pdf_path}]"

    try:
        doc = fitz.open(pdf_path)
        text_parts = []

        pages_to_read = min(len(doc), max_pages) if max_pages else len(doc)

        for page_num in range(pages_to_read):
            page = doc[page_num]
            text = page.get_text()
            if text.strip():
                text_parts.append(f"--- Page {page_num + 1} ---\n{text}")

        doc.close()
        return "\n\n".join(text_parts)

    except Exception as e:
        return f"[Error extracting PDF: {str(e)}]"


def extract_pdf_sections(
    pdf_path: str | Path,
    keywords: list[str],
    context_pages: int = 1
) -> list[dict]:
    """
    Extract sections from PDF that contain specific keywords.

    Args:
        pdf_path: Path to PDF file
        keywords: Keywords to search for
        context_pages: Number of pages before/after to include

    Returns:
        List of dicts with page numbers and text
    """
    try:
        import fitz
    except ImportError:
        return []

    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        return []

    sections = []
    keywords_lower = [k.lower() for k in keywords]

    try:
        doc = fitz.open(pdf_path)

        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text().lower()

            # Check if page contains any keywords
            for keyword in keywords_lower:
                if keyword in text:
                    # Extract this page and context
                    start_page = max(0, page_num - context_pages)
                    end_page = min(len(doc), page_num + context_pages + 1)

                    section_text = []
                    for p in range(start_page, end_page):
                        section_text.append(doc[p].get_text())

                    sections.append({
                        "keyword": keyword,
                        "page": page_num + 1,
                        "text": "\n".join(section_text),
                        "start_page": start_page + 1,
                        "end_page": end_page,
                    })
                    break  # Only add once per page

        doc.close()

    except Exception:
        pass

    return sections


def read_text_file(file_path: str | Path, max_chars: int = 50000) -> str:
    """
    Read a text file.

    Args:
        file_path: Path to text file
        max_chars: Maximum characters to read

    Returns:
        File content
    """
    file_path = Path(file_path)
    if not file_path.exists():
        return f"[Error: File not found: {file_path}]"

    try:
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read(max_chars)
            if len(content) == max_chars:
                content += "\n[... truncated ...]"
            return content
    except Exception as e:
        return f"[Error reading file: {str(e)}]"


def load_material(material: Material | dict) -> Material:
    """
    Load content for a material entry.

    Args:
        material: Material object or dict with path and material_type

    Returns:
        Material with content loaded
    """
    if isinstance(material, dict):
        material = Material(
            path=material["path"],
            material_type=material["material_type"],
        )

    path = Path(material.path)

    if material.material_type == "paper" and path.suffix.lower() == ".pdf":
        material.content = extract_pdf_text(path)
        # Try to extract title from first page
        if material.content and not material.content.startswith("[Error"):
            lines = material.content.split("\n")
            for line in lines[:20]:  # Check first 20 lines
                line = line.strip()
                if len(line) > 10 and len(line) < 200:
                    material.title = line
                    break
    else:
        material.content = read_text_file(path)
        material.title = path.name

    return material


# =============================================================================
# WEB SEARCH
# =============================================================================

def create_web_search_tool():
    """
    Create a Tavily web search tool.

    Returns:
        TavilySearchResults tool or None if API key not available
    """
    if not TAVILY_API_KEY:
        return None

    os.environ["TAVILY_API_KEY"] = TAVILY_API_KEY

    return TavilySearchResults(
        max_results=5,
        search_depth="advanced",
        include_answer=True,
        include_raw_content=False,
    )


@tool
def search_tool_documentation(query: str) -> str:
    """
    Search the web for documentation about scientific computing tools.

    Use this to find official documentation, benchmarks, and resource
    requirements for bioinformatics, astronomy, or other scientific tools.

    Args:
        query: Search query about a tool or its resource requirements

    Returns:
        Search results with relevant information
    """
    if not TAVILY_API_KEY:
        return "[Web search unavailable: TAVILY_API_KEY not set]"

    try:
        from tavily import TavilyClient
        client = TavilyClient(api_key=TAVILY_API_KEY)

        response = client.search(
            query=query,
            search_depth="advanced",
            max_results=5,
            include_answer=True,
        )

        # Format results
        results = []

        if response.get("answer"):
            results.append(f"Summary: {response['answer']}\n")

        for item in response.get("results", []):
            results.append(
                f"Source: {item.get('url', 'Unknown')}\n"
                f"Title: {item.get('title', 'No title')}\n"
                f"Content: {item.get('content', 'No content')}\n"
            )

        return "\n---\n".join(results) if results else "No results found"

    except Exception as e:
        return f"[Search error: {str(e)}]"


def web_search(query: str) -> list[dict]:
    """
    Perform a web search and return structured results.

    Args:
        query: Search query

    Returns:
        List of search result dicts
    """
    if not TAVILY_API_KEY:
        return []

    try:
        from tavily import TavilyClient
        client = TavilyClient(api_key=TAVILY_API_KEY)

        response = client.search(
            query=query,
            search_depth="advanced",
            max_results=5,
            include_answer=True,
        )

        results = []

        for item in response.get("results", []):
            results.append({
                "url": item.get("url", ""),
                "title": item.get("title", ""),
                "content": item.get("content", ""),
                "score": item.get("score", 0.0),
            })

        return results

    except Exception:
        return []


# =============================================================================
# EVIDENCE CREATION HELPERS
# =============================================================================

def create_evidence_from_material(
    content: str,
    material: Material,
    extraction_method: str = "summary"
) -> Evidence:
    """
    Create an Evidence object from material content.

    Args:
        content: The extracted content
        material: Source material
        extraction_method: How the content was extracted

    Returns:
        Evidence object
    """
    # Determine source type and reliability based on material type
    if material.material_type == "paper":
        source_type = "peer_reviewed"
        reliability = SOURCE_RELIABILITY["peer_reviewed"]
    elif material.material_type == "documentation":
        source_type = "official_docs"
        reliability = SOURCE_RELIABILITY["official_docs"]
    else:
        source_type = "web_general"
        reliability = SOURCE_RELIABILITY["web_general"]

    return Evidence(
        content=content,
        source_type=source_type,
        source_ref=f"{material.material_type}:{material.path}",
        extraction_method=extraction_method,
        raw_context=material.content[:500] if material.content else "",
        reliability=reliability,
    )


def create_evidence_from_web(
    content: str,
    url: str,
    is_authoritative: bool = False
) -> Evidence:
    """
    Create an Evidence object from web search result.

    Args:
        content: The content from the web
        url: Source URL
        is_authoritative: Whether this is from an authoritative source

    Returns:
        Evidence object
    """
    source_type = "web_authoritative" if is_authoritative else "web_general"
    reliability = SOURCE_RELIABILITY[source_type]

    # Check for known authoritative domains
    authoritative_domains = [
        "github.com", "readthedocs.io", "bioconductor.org",
        "broadinstitute.org", "ncbi.nlm.nih.gov", "ebi.ac.uk",
        "documentation", "docs.", "wiki."
    ]

    for domain in authoritative_domains:
        if domain in url.lower():
            source_type = "web_authoritative"
            reliability = SOURCE_RELIABILITY["web_authoritative"]
            break

    return Evidence(
        content=content,
        source_type=source_type,
        source_ref=f"web:{url}",
        extraction_method="summary",
        reliability=reliability,
    )


def create_evidence_from_kb(
    content: str,
    tool_name: str,
    sources: list[str]
) -> Evidence:
    """
    Create an Evidence object from knowledge base.

    Args:
        content: The knowledge base content
        tool_name: Name of the tool
        sources: Original sources for the KB entry

    Returns:
        Evidence object
    """
    return Evidence(
        content=content,
        source_type="knowledge_base",
        source_ref=f"kb:{tool_name}",
        extraction_method="direct_quote",
        raw_context=f"Sources: {', '.join(sources)}",
        reliability=SOURCE_RELIABILITY["knowledge_base"],
    )


# =============================================================================
# GITHUB SEARCH
# =============================================================================

def github_search_repos(tool_name: str, limit: int = 3) -> list[dict]:
    """
    Search GitHub for repositories related to a tool.

    Args:
        tool_name: Name of the tool to search for
        limit: Maximum number of repos to return

    Returns:
        List of repo info dicts with name, full_name, description, url, stars
    """
    import subprocess
    import json

    try:
        # Use gh CLI to search repos
        result = subprocess.run(
            ["gh", "search", "repos", tool_name, "--limit", str(limit), "--json",
             "name,fullName,description,url,stargazersCount"],
            capture_output=True,
            text=True,
            timeout=30,
        )

        if result.returncode != 0:
            return []

        repos = json.loads(result.stdout)
        return [
            {
                "name": r.get("name", ""),
                "full_name": r.get("fullName", ""),
                "description": r.get("description", ""),
                "url": r.get("url", ""),
                "stars": r.get("stargazersCount", 0),
            }
            for r in repos
        ]

    except Exception:
        return []


def github_fetch_readme(repo_full_name: str) -> str:
    """
    Fetch README content from a GitHub repository.

    Args:
        repo_full_name: Full repo name (e.g., "lh3/bwa")

    Returns:
        README content or error message
    """
    import subprocess

    try:
        # Try to get README.md content via gh api
        result = subprocess.run(
            ["gh", "api", f"repos/{repo_full_name}/readme", "--jq", ".content"],
            capture_output=True,
            text=True,
            timeout=30,
        )

        if result.returncode != 0:
            return f"[Error fetching README: {result.stderr}]"

        # Content is base64 encoded
        import base64
        content = base64.b64decode(result.stdout.strip()).decode("utf-8", errors="replace")
        return content

    except Exception as e:
        return f"[Error: {str(e)}]"


def github_search_issues(repo_full_name: str, keywords: list[str], limit: int = 5) -> list[dict]:
    """
    Search issues in a GitHub repository for specific keywords.

    Args:
        repo_full_name: Full repo name (e.g., "lh3/bwa")
        keywords: Keywords to search for (e.g., ["memory", "threads", "requirements"])
        limit: Maximum number of issues to return

    Returns:
        List of issue dicts with title, body, url
    """
    import subprocess
    import json

    try:
        # Build search query
        keyword_query = " OR ".join(keywords)
        query = f"repo:{repo_full_name} {keyword_query}"

        result = subprocess.run(
            ["gh", "search", "issues", query, "--limit", str(limit),
             "--json", "title,body,url,state"],
            capture_output=True,
            text=True,
            timeout=30,
        )

        if result.returncode != 0:
            return []

        issues = json.loads(result.stdout)
        return [
            {
                "title": i.get("title", ""),
                "body": (i.get("body", "") or "")[:2000],  # Limit body length
                "url": i.get("url", ""),
                "state": i.get("state", ""),
            }
            for i in issues
        ]

    except Exception:
        return []


def github_search_code(repo_full_name: str, keywords: list[str], limit: int = 5) -> list[dict]:
    """
    Search code in a GitHub repository for specific keywords.

    Args:
        repo_full_name: Full repo name
        keywords: Keywords to search for
        limit: Maximum results

    Returns:
        List of code match dicts
    """
    import subprocess
    import json

    try:
        results = []
        for keyword in keywords[:2]:  # Limit keywords to avoid too many API calls
            result = subprocess.run(
                ["gh", "search", "code", keyword, f"--repo={repo_full_name}",
                 "--limit", str(limit), "--json", "path,repository,textMatches"],
                capture_output=True,
                text=True,
                timeout=30,
            )

            if result.returncode == 0:
                matches = json.loads(result.stdout)
                for m in matches:
                    text_matches = m.get("textMatches", [])
                    fragments = [tm.get("fragment", "") for tm in text_matches[:2]]
                    results.append({
                        "path": m.get("path", ""),
                        "keyword": keyword,
                        "fragments": fragments,
                    })

        return results[:limit]

    except Exception:
        return []


def github_research_tool(tool_name: str) -> dict:
    """
    Comprehensive GitHub research for a tool.

    Searches for the tool's repo, fetches README, and searches issues
    for resource-related information.

    Args:
        tool_name: Name of the tool (e.g., "bwa", "gatk", "picard")

    Returns:
        Dict with repo info, readme content, and relevant issues
    """
    result = {
        "tool_name": tool_name,
        "repos": [],
        "readme": None,
        "issues": [],
        "error": None,
    }

    # Search for repos
    repos = github_search_repos(tool_name, limit=3)
    result["repos"] = repos

    if not repos:
        result["error"] = f"No GitHub repos found for '{tool_name}'"
        return result

    # Get the most starred repo (likely the official one)
    best_repo = max(repos, key=lambda r: r.get("stars", 0))
    result["best_repo"] = best_repo

    # Fetch README from best repo
    readme = github_fetch_readme(best_repo["full_name"])
    if not readme.startswith("[Error"):
        result["readme"] = readme

    # Search issues for resource-related keywords
    resource_keywords = ["memory", "RAM", "threads", "CPU", "requirements", "performance", "benchmark"]
    issues = github_search_issues(best_repo["full_name"], resource_keywords, limit=5)
    result["issues"] = issues

    return result


def create_evidence_from_github(
    content: str,
    source_url: str,
    source_type: str = "readme"
) -> Evidence:
    """
    Create an Evidence object from GitHub source.

    Args:
        content: The content from GitHub
        source_url: GitHub URL
        source_type: Type of source (readme, issue, code)

    Returns:
        Evidence object
    """
    # GitHub official docs are quite reliable
    reliability = SOURCE_RELIABILITY.get("official_docs", 0.85)

    if source_type == "issue":
        # Issues are user reports, less reliable
        reliability = SOURCE_RELIABILITY.get("web_general", 0.50)

    return Evidence(
        content=content,
        source_type="github_" + source_type,
        source_ref=f"github:{source_url}",
        extraction_method="summary",
        reliability=reliability,
    )
