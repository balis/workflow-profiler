"""Data models for Workflow Profiler agent."""

from dataclasses import dataclass, field
from typing import Optional, Any
from enum import Enum
from datetime import datetime


class ResourceCategory(Enum):
    """Task resource consumption category."""
    CPU_BOUND = "CPU_bound"
    IO_BOUND = "IO_bound"
    MEMORY_BOUND = "memory_bound"
    BALANCED = "balanced"
    UNKNOWN = "unknown"


class VerificationStatus(Enum):
    """Claim verification status."""
    VERIFIED = "verified"
    UNCERTAIN = "uncertain"
    CONTRADICTED = "contradicted"
    PENDING = "pending"


@dataclass
class Evidence:
    """A piece of raw evidence from a source."""
    content: str
    source_type: str  # "peer_reviewed", "official_docs", "web", "knowledge_base", "inferred"
    source_ref: str  # "paper:filename.pdf:page X", "web:https://...", "kb:tool_name"
    extraction_method: str = "direct_quote"  # "direct_quote", "summary", "inference"
    raw_context: str = ""  # Surrounding text for verification
    reliability: float = 0.5

    def to_dict(self) -> dict:
        return {
            "content": self.content,
            "source_type": self.source_type,
            "source_ref": self.source_ref,
            "extraction_method": self.extraction_method,
            "reliability": self.reliability,
        }


@dataclass
class Claim:
    """A claim derived from evidence."""
    statement: str
    evidence: list[Evidence] = field(default_factory=list)
    evidence_indices: list[int] = field(default_factory=list)
    reasoning: str = ""
    confidence: float = 0.0
    verification_status: VerificationStatus = VerificationStatus.PENDING
    contradictions: list[Evidence] = field(default_factory=list)
    issues_found: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "statement": self.statement,
            "reasoning": self.reasoning,
            "confidence": self.confidence,
            "verification_status": self.verification_status.value,
            "evidence": [e.to_dict() for e in self.evidence],
            "issues_found": self.issues_found,
        }


@dataclass
class ResearchQuestion:
    """A question the agent needs to answer."""
    question: str
    task_type: str
    information_type: str  # "cpu_usage", "memory_usage", "io_pattern", "description"
    required_confidence: float = 0.7
    fallback_strategy: str = "use_defaults"
    search_strategy: str = "Check materials first, then KB, then web search"
    answered: bool = False


@dataclass
class TaskProfile:
    """Resource profile for a workflow task."""
    task_type: str
    tool_identified: Optional[str] = None
    category: ResourceCategory = ResourceCategory.UNKNOWN

    # Resource characteristics
    cpu_util: Optional[float] = None
    cpu_util_confidence: float = 0.0
    memory_mb: Optional[float] = None
    memory_confidence: float = 0.0
    duration_s: Optional[float] = None
    io_pattern: Optional[str] = None  # "read_heavy", "write_heavy", "balanced"

    # Provenance
    description: str = ""
    sources: list[str] = field(default_factory=list)
    overall_confidence: float = 0.0
    warnings: list[str] = field(default_factory=list)
    reasoning: str = ""

    def to_dict(self) -> dict:
        return {
            "task_type": self.task_type,
            "tool_identified": self.tool_identified,
            "category": self.category.value,
            "cpu_util": self.cpu_util,
            "cpu_util_confidence": self.cpu_util_confidence,
            "memory_mb": self.memory_mb,
            "memory_confidence": self.memory_confidence,
            "duration_s": self.duration_s,
            "io_pattern": self.io_pattern,
            "description": self.description,
            "sources": self.sources,
            "overall_confidence": self.overall_confidence,
            "warnings": self.warnings,
            "reasoning": self.reasoning,
        }


@dataclass
class Recommendation:
    """Resource recommendation for a task."""
    task_type: str
    cpu_request: str
    cpu_limit: str
    memory_request: str
    memory_limit: str
    cluster_size: Optional[int] = None
    confidence: float = 0.0
    rationale: str = ""
    warnings: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)  # URLs/references supporting this recommendation

    def to_dict(self) -> dict:
        return {
            "task_type": self.task_type,
            "cpu_request": self.cpu_request,
            "cpu_limit": self.cpu_limit,
            "memory_request": self.memory_request,
            "memory_limit": self.memory_limit,
            "cluster_size": self.cluster_size,
            "confidence": self.confidence,
            "rationale": self.rationale,
            "warnings": self.warnings,
            "sources": self.sources,
        }


@dataclass
class Material:
    """A discovered material (paper, documentation, etc.)."""
    path: str
    material_type: str  # "paper", "documentation", "metadata", "workflow"
    content: str = ""
    title: str = ""
    page_count: int = 0
    relevant_sections: list[dict] = field(default_factory=list)


@dataclass
class GraphMetrics:
    """Structural metrics from workflow DAG analysis."""
    total_tasks: int = 0
    unique_task_types: int = 0
    task_counts: dict[str, int] = field(default_factory=dict)
    max_parallelism: int = 0
    critical_path_length: int = 0
    parallelism_by_level: list[int] = field(default_factory=list)
    bottlenecks: list[str] = field(default_factory=list)


@dataclass
class WorkingMemory:
    """
    Working memory for the agent.
    Explicit separation of facts vs hypotheses.
    """
    # Verified facts (high confidence)
    facts: dict[str, Claim] = field(default_factory=dict)

    # Hypotheses under investigation
    hypotheses: dict[str, Claim] = field(default_factory=dict)

    # Raw evidence store (per task)
    evidence: dict[str, list[Evidence]] = field(default_factory=dict)

    # Research state
    questions_pending: list[ResearchQuestion] = field(default_factory=list)
    questions_answered: list[ResearchQuestion] = field(default_factory=list)

    # Audit trail
    reasoning_trace: list[dict] = field(default_factory=list)

    def add_evidence(self, task_type: str, evidence: Evidence) -> None:
        """Add evidence for a task."""
        if task_type not in self.evidence:
            self.evidence[task_type] = []
        self.evidence[task_type].append(evidence)

    def get_evidence(self, task_type: str) -> list[Evidence]:
        """Get all evidence for a task."""
        return self.evidence.get(task_type, [])

    def add_trace(self, step: str, details: dict) -> None:
        """Add a step to the reasoning trace."""
        self.reasoning_trace.append({
            "step": step,
            "timestamp": datetime.now().isoformat(),
            **details
        })


@dataclass
class KBToolProfile:
    """Tool profile from knowledge base."""
    name: str
    aliases: list[str] = field(default_factory=list)
    category: str = "unknown"
    domain: str = ""
    description: str = ""
    cpu_util: Optional[float] = None
    memory_mb: Optional[float] = None
    duration_s: Optional[float] = None
    io_pattern: Optional[str] = None
    confidence: float = 0.5
    sources: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, name: str, data: dict) -> "KBToolProfile":
        return cls(
            name=name,
            aliases=data.get("aliases", []),
            category=data.get("category", "unknown"),
            domain=data.get("domain", ""),
            description=data.get("description", ""),
            cpu_util=data.get("cpu_util"),
            memory_mb=data.get("memory_mb"),
            duration_s=data.get("duration_s"),
            io_pattern=data.get("io_pattern"),
            confidence=data.get("confidence", 0.5),
            sources=data.get("sources", []),
        )

    def to_task_profile(self, task_type: str) -> TaskProfile:
        """Convert to TaskProfile."""
        category = ResourceCategory.UNKNOWN
        try:
            category = ResourceCategory(self.category)
        except ValueError:
            pass

        return TaskProfile(
            task_type=task_type,
            tool_identified=self.name,
            category=category,
            cpu_util=self.cpu_util,
            cpu_util_confidence=self.confidence,
            memory_mb=self.memory_mb,
            memory_confidence=self.confidence,
            duration_s=self.duration_s,
            io_pattern=self.io_pattern,
            description=self.description,
            sources=[f"knowledge_base:{self.name}"] + self.sources,
            overall_confidence=self.confidence,
        )
