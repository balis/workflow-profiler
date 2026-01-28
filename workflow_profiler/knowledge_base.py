"""Knowledge base management for Workflow Profiler agent."""

from pathlib import Path
from typing import Optional
import yaml

from .models import KBToolProfile
from .config import KNOWLEDGE_BASE_PATH


class KnowledgeBase:
    """
    Manages the tool knowledge base.
    Provides lookup and matching for workflow task types.
    """

    def __init__(self, kb_path: Optional[Path] = None):
        self.kb_path = kb_path or KNOWLEDGE_BASE_PATH
        self.tools: dict[str, KBToolProfile] = {}
        self.alias_map: dict[str, str] = {}  # alias -> canonical name
        self.defaults: dict[str, dict] = {}
        self._load()

    def _load(self) -> None:
        """Load knowledge base from YAML file."""
        if not self.kb_path.exists():
            return

        with open(self.kb_path, "r") as f:
            data = yaml.safe_load(f)

        # Load tool profiles
        tools_data = data.get("tools", {})
        for name, tool_data in tools_data.items():
            profile = KBToolProfile.from_dict(name, tool_data)
            self.tools[name.lower()] = profile

            # Build alias map
            for alias in profile.aliases:
                self.alias_map[alias.lower()] = name.lower()

        # Load defaults
        self.defaults = data.get("defaults", {})

    def lookup(self, task_type: str) -> Optional[KBToolProfile]:
        """
        Look up a tool profile by name or alias.

        Args:
            task_type: The task type string (executable name, tool name, etc.)

        Returns:
            KBToolProfile if found, None otherwise
        """
        # Clean up the task type
        clean_type = self._normalize_name(task_type)

        # Direct lookup
        if clean_type in self.tools:
            return self.tools[clean_type]

        # Alias lookup
        if clean_type in self.alias_map:
            canonical = self.alias_map[clean_type]
            return self.tools.get(canonical)

        # Fuzzy matching - check if task_type contains a known tool name
        for tool_name, profile in self.tools.items():
            if tool_name in clean_type or clean_type in tool_name:
                return profile
            for alias in profile.aliases:
                if alias.lower() in clean_type or clean_type in alias.lower():
                    return profile

        return None

    def _normalize_name(self, name: str) -> str:
        """Normalize a tool name for lookup."""
        # Remove path components
        if "/" in name:
            name = name.split("/")[-1]

        # Remove common extensions
        for ext in [".sh", ".py", ".jar", ".pl"]:
            if name.endswith(ext):
                name = name[:-len(ext)]

        # Remove version numbers (e.g., samtools-1.9 -> samtools)
        parts = name.split("-")
        if len(parts) > 1 and parts[-1].replace(".", "").isdigit():
            name = "-".join(parts[:-1])

        return name.lower()

    def get_default_profile(self, category: str = "unknown") -> dict:
        """Get default profile for a category."""
        return self.defaults.get(category, self.defaults.get("unknown", {}))

    def list_tools(self) -> list[str]:
        """List all known tool names."""
        return list(self.tools.keys())

    def list_domains(self) -> list[str]:
        """List all domains in the knowledge base."""
        domains = set()
        for profile in self.tools.values():
            if profile.domain:
                domains.add(profile.domain)
        return sorted(domains)

    def get_tools_by_domain(self, domain: str) -> list[KBToolProfile]:
        """Get all tools in a specific domain."""
        return [
            profile for profile in self.tools.values()
            if profile.domain.lower() == domain.lower()
        ]

    def get_similar_tools(self, task_type: str, limit: int = 5) -> list[KBToolProfile]:
        """
        Find tools similar to the given task type.
        Useful for finding related tools when exact match isn't found.
        """
        clean_type = self._normalize_name(task_type)
        scored = []

        for tool_name, profile in self.tools.items():
            score = self._similarity_score(clean_type, tool_name, profile)
            if score > 0:
                scored.append((score, profile))

        # Sort by score descending
        scored.sort(key=lambda x: x[0], reverse=True)

        return [profile for _, profile in scored[:limit]]

    def _similarity_score(self, query: str, tool_name: str, profile: KBToolProfile) -> float:
        """Compute similarity score between query and tool."""
        score = 0.0

        # Exact match
        if query == tool_name:
            return 1.0

        # Substring match
        if query in tool_name:
            score += 0.5
        if tool_name in query:
            score += 0.3

        # Alias match
        for alias in profile.aliases:
            if query == alias.lower():
                return 0.9
            if query in alias.lower() or alias.lower() in query:
                score += 0.4
                break

        # Domain match (weak signal)
        if profile.domain and profile.domain.lower() in query:
            score += 0.1

        return min(score, 1.0)

    def format_tool_info(self, profile: KBToolProfile) -> str:
        """Format tool profile as human-readable string."""
        lines = [
            f"Tool: {profile.name}",
            f"  Domain: {profile.domain}",
            f"  Category: {profile.category}",
            f"  Description: {profile.description}",
        ]

        if profile.cpu_util is not None:
            lines.append(f"  CPU Utilization: {profile.cpu_util:.0%}")
        if profile.memory_mb is not None:
            lines.append(f"  Memory: {profile.memory_mb} MB")
        if profile.io_pattern:
            lines.append(f"  I/O Pattern: {profile.io_pattern}")
        if profile.sources:
            lines.append(f"  Sources: {', '.join(profile.sources[:2])}")

        lines.append(f"  Confidence: {profile.confidence:.0%}")

        return "\n".join(lines)


# Singleton instance for easy access
_kb_instance: Optional[KnowledgeBase] = None


def get_knowledge_base() -> KnowledgeBase:
    """Get or create the knowledge base singleton."""
    global _kb_instance
    if _kb_instance is None:
        _kb_instance = KnowledgeBase()
    return _kb_instance


def lookup_tool(task_type: str) -> Optional[KBToolProfile]:
    """Convenience function to look up a tool."""
    return get_knowledge_base().lookup(task_type)
