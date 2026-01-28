"""Workflow Profiler - AI-powered workflow resource profiling.

Analyzes HyperFlow workflow DAGs and recommends Kubernetes resource allocations
using an LLM-powered research and reasoning loop.
"""

from .agent import WorkflowProfilerAgent, run_agent
from .models import (
    TaskProfile,
    Recommendation,
    Material,
    GraphMetrics,
    WorkingMemory,
    ResearchQuestion,
    Claim,
    Evidence,
    KBToolProfile,
    ResourceCategory,
    VerificationStatus,
)
from .parser import (
    parse_workflow,
    extract_task_types,
    compute_graph_metrics,
    discover_materials,
)
from .knowledge_base import get_knowledge_base, lookup_tool, KnowledgeBase
from .output import generate_yaml_output, generate_markdown_report, generate_outputs

__version__ = "0.1.0"

__all__ = [
    # Agent
    "WorkflowProfilerAgent",
    "run_agent",
    # Models
    "TaskProfile",
    "Recommendation",
    "Material",
    "GraphMetrics",
    "WorkingMemory",
    "ResearchQuestion",
    "Claim",
    "Evidence",
    "KBToolProfile",
    "ResourceCategory",
    "VerificationStatus",
    # Parser
    "parse_workflow",
    "extract_task_types",
    "compute_graph_metrics",
    "discover_materials",
    # Knowledge Base
    "get_knowledge_base",
    "lookup_tool",
    "KnowledgeBase",
    # Output
    "generate_yaml_output",
    "generate_markdown_report",
    "generate_outputs",
]
