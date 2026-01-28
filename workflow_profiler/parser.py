"""HyperFlow workflow JSON parser."""

import json
from pathlib import Path
from typing import Optional, Tuple, List
import networkx as nx

from .models import GraphMetrics
from .workflow_extractor import (
    WorkflowExtractor,
    TaskSignature,
    format_all_signatures_for_llm,
)


def parse_workflow(workflow_path: str | Path) -> tuple[nx.DiGraph, dict]:
    """
    Parse a HyperFlow workflow JSON file into a NetworkX directed graph.

    Args:
        workflow_path: Path to workflow.json file

    Returns:
        Tuple of (NetworkX DiGraph, workflow metadata dict)
    """
    workflow_path = Path(workflow_path)

    with open(workflow_path, "r") as f:
        workflow_data = json.load(f)

    graph = nx.DiGraph()

    # Extract workflow metadata
    metadata = {
        "name": workflow_data.get("name", "unknown"),
        "version": workflow_data.get("version", ""),
        "workflow_dir": str(workflow_path.parent),
    }

    # Build signal -> producer mapping
    # Signals are the edges in HyperFlow - they connect outputs to inputs
    signal_producers: dict[int, str] = {}  # signal_id -> node_id
    signal_consumers: dict[int, list[str]] = {}  # signal_id -> [node_ids]

    processes = workflow_data.get("processes", [])

    # First pass: create nodes and map signal producers
    # Use index as unique node ID since process names can be duplicated
    for idx, proc in enumerate(processes):
        proc_name = proc.get("name", "")
        proc_type = proc.get("type", "")

        # Create unique node ID using index
        node_id = f"{idx}:{proc_name}" if proc_name else f"{idx}"

        # Extract executable from config if present
        executable = ""
        config = proc.get("config", {})
        if isinstance(config, dict):
            executor = config.get("executor", {})
            if isinstance(executor, dict):
                executable = executor.get("executable", "")

        # Add node with attributes
        graph.add_node(node_id,
                       name=proc_name,
                       type=proc_type,
                       executable=executable,
                       config=config,
                       process_index=idx)

        # Map output signals to this process
        for sig_id in proc.get("outs", []) or []:
            signal_producers[sig_id] = node_id

    # Second pass: map signal consumers and create edges
    for idx, proc in enumerate(processes):
        proc_name = proc.get("name", "")
        node_id = f"{idx}:{proc_name}" if proc_name else f"{idx}"

        for sig_id in proc.get("ins", []) or []:
            if sig_id not in signal_consumers:
                signal_consumers[sig_id] = []
            signal_consumers[sig_id].append(node_id)

            # Create edge from producer to consumer
            if sig_id in signal_producers:
                producer = signal_producers[sig_id]
                graph.add_edge(producer, node_id, signal_id=sig_id)

    return graph, metadata


def extract_task_types(graph: nx.DiGraph) -> dict[str, list[str]]:
    """
    Extract unique task types from workflow graph.

    Uses task NAME as the primary identifier since the same executable
    can have very different functions (e.g., picard's SortSam vs MarkDuplicates).

    Returns:
        Dict mapping task_type (task name) to list of node IDs with that type
    """
    task_types: dict[str, list[str]] = {}

    for node, attrs in graph.nodes(data=True):
        # Use task name as primary identifier - it's semantically meaningful
        task_type = attrs.get("name", "") or attrs.get("type", "unknown")

        if task_type not in task_types:
            task_types[task_type] = []
        task_types[task_type].append(node)

    return task_types


def extract_task_info(graph: nx.DiGraph) -> dict[str, dict]:
    """
    Extract detailed information about each task type for LLM analysis.

    Returns:
        Dict mapping task_type to rich info dict containing:
        - executable: the wrapper/binary being called
        - function: the specific function being invoked (first arg or -T value)
        - key_params: parameters that may affect resource usage
        - count: number of instances of this task type
        - example_args: full argument list from one instance
    """
    task_info: dict[str, dict] = {}

    for node, attrs in graph.nodes(data=True):
        task_name = attrs.get("name", "") or attrs.get("type", "unknown")

        if task_name in task_info:
            task_info[task_name]["count"] += 1
            continue

        config = attrs.get("config", {})
        executor = config.get("executor", {}) if isinstance(config, dict) else {}
        executable = executor.get("executable", "") if isinstance(executor, dict) else ""
        args = executor.get("args", []) if isinstance(executor, dict) else []

        # Extract the function being called
        function = _extract_function_from_args(executable, args)

        # Extract key parameters that affect resource usage
        key_params = _extract_key_params(args)

        task_info[task_name] = {
            "executable": executable,
            "function": function,
            "key_params": key_params,
            "count": 1,
            "example_args": args[:10],  # First 10 args as example
        }

    return task_info


def _extract_function_from_args(executable: str, args: list) -> str:
    """
    Extract the specific function being called from arguments.

    Many tools use the first argument or a flag to specify the function:
    - BWA: first arg is command (mem, aln, sampe, etc.)
    - GATK: -T flag specifies the tool
    - Picard: first arg is the jar file (SortSam.jar, MarkDuplicates.jar, etc.)
    """
    if not args:
        return ""

    # GATK style: -T ToolName
    for i, arg in enumerate(args):
        if arg == "-T" and i + 1 < len(args):
            return args[i + 1]

    # First argument is often the function/command
    first_arg = args[0] if args else ""

    # Picard style: SomeFunction.jar -> SomeFunction
    if first_arg.endswith(".jar"):
        return first_arg.replace(".jar", "")

    # BWA/general style: first arg is the command
    if not first_arg.startswith("-"):
        return first_arg

    return ""


def _extract_key_params(args: list) -> dict:
    """
    Extract parameters that may affect resource usage.

    Looks for:
    - Thread counts (-t, -nt, --threads)
    - Memory settings (MAX_RECORDS_IN_RAM, -Xmx, etc.)
    - Parallelism flags
    """
    key_params = {}

    for i, arg in enumerate(args):
        # Thread parameters
        if arg in ["-t", "-nt", "--threads", "-nct"] and i + 1 < len(args):
            try:
                key_params["threads"] = int(args[i + 1])
            except (ValueError, IndexError):
                pass

        # Picard/Java style key=value params
        if "=" in str(arg):
            key, _, value = str(arg).partition("=")
            if key in ["MAX_RECORDS_IN_RAM", "TMP_DIR", "VALIDATION_STRINGENCY"]:
                key_params[key] = value
            # Java memory settings
            if key.startswith("-Xmx") or key.startswith("-Xms"):
                key_params["java_memory"] = arg

    return key_params


def get_process_details(graph: nx.DiGraph, process_name: str) -> Optional[dict]:
    """Get detailed information about a specific process."""
    if process_name not in graph.nodes:
        return None

    attrs = graph.nodes[process_name]
    predecessors = list(graph.predecessors(process_name))
    successors = list(graph.successors(process_name))

    return {
        "name": process_name,
        "type": attrs.get("type", ""),
        "executable": attrs.get("executable", ""),
        "config": attrs.get("config", {}),
        "predecessors": predecessors,
        "successors": successors,
        "in_degree": len(predecessors),
        "out_degree": len(successors),
    }


def compute_graph_metrics(graph: nx.DiGraph) -> GraphMetrics:
    """
    Compute structural metrics from workflow DAG.

    Returns:
        GraphMetrics with parallelism, critical path, bottleneck analysis
    """
    metrics = GraphMetrics()

    if len(graph.nodes) == 0:
        return metrics

    metrics.total_tasks = len(graph.nodes)

    # Count task types
    task_types = extract_task_types(graph)
    metrics.unique_task_types = len(task_types)
    metrics.task_counts = {t: len(procs) for t, procs in task_types.items()}

    # Compute levels (topological generations) for parallelism analysis
    try:
        levels = _compute_levels(graph)
        metrics.parallelism_by_level = [len(nodes) for nodes in levels]
        metrics.max_parallelism = max(metrics.parallelism_by_level) if metrics.parallelism_by_level else 0
    except nx.NetworkXUnfeasible:
        # Graph has cycles - shouldn't happen for valid workflows
        metrics.max_parallelism = 1
        metrics.parallelism_by_level = []

    # Compute critical path length
    try:
        metrics.critical_path_length = nx.dag_longest_path_length(graph) + 1
    except nx.NetworkXUnfeasible:
        metrics.critical_path_length = 0

    # Identify bottlenecks (high in-degree or out-degree nodes)
    metrics.bottlenecks = _identify_bottlenecks(graph)

    return metrics


def _compute_levels(graph: nx.DiGraph) -> list[list[str]]:
    """
    Compute topological levels (generations) of the DAG.
    Nodes at the same level can potentially execute in parallel.
    """
    if len(graph.nodes) == 0:
        return []

    # Use topological generations from NetworkX
    levels = list(nx.topological_generations(graph))
    return [list(gen) for gen in levels]


def _identify_bottlenecks(graph: nx.DiGraph, threshold: float = 0.1) -> list[str]:
    """
    Identify potential bottleneck nodes in the workflow.

    Bottlenecks are nodes with high in-degree or out-degree relative to
    the total number of nodes, or nodes on the critical path with many
    dependents.
    """
    bottlenecks = []
    n_nodes = len(graph.nodes)

    if n_nodes == 0:
        return bottlenecks

    # Calculate degree threshold
    degree_threshold = max(3, int(n_nodes * threshold))

    for node in graph.nodes:
        in_deg = graph.in_degree(node)
        out_deg = graph.out_degree(node)

        # High fan-in (many dependencies must complete before this runs)
        if in_deg >= degree_threshold:
            bottlenecks.append(node)
        # High fan-out (many tasks waiting on this)
        elif out_deg >= degree_threshold:
            if node not in bottlenecks:
                bottlenecks.append(node)

    return bottlenecks


def discover_materials(workflow_dir: str | Path) -> list[dict]:
    """
    Discover all relevant materials in the workflow directory.

    Looks for:
    - PDF files (papers, documentation)
    - Text files (README, WORKFLOW-INFO, etc.)
    - Metadata files (YAML, JSON)

    Excludes:
    - Agent output files (workflow_resources.*, workflow_profiler_trace_*.log)

    Returns:
        List of dicts with path and material_type
    """
    workflow_dir = Path(workflow_dir)
    materials = []

    # Patterns to exclude (agent's own output files)
    exclude_patterns = [
        "workflow_resources.*",
        "workflow_profiler_trace_*.log",
        "describe_test.*",  # Output from test_describe.py
        "*_resources.yaml",
        "*_resources.md",
    ]

    def is_excluded(path: Path) -> bool:
        """Check if path matches any exclusion pattern."""
        name = path.name
        for pattern in exclude_patterns:
            import fnmatch
            if fnmatch.fnmatch(name, pattern):
                return True
        return False

    # PDF files (likely papers or documentation)
    for pdf_path in workflow_dir.glob("**/*.pdf"):
        if not is_excluded(pdf_path):
            materials.append({
                "path": str(pdf_path),
                "material_type": "paper",
                "filename": pdf_path.name,
            })

    # Text files
    text_patterns = ["*.txt", "*.md", "README*", "WORKFLOW-INFO*"]
    for pattern in text_patterns:
        for txt_path in workflow_dir.glob(pattern):
            if txt_path.is_file() and not is_excluded(txt_path):
                materials.append({
                    "path": str(txt_path),
                    "material_type": "documentation",
                    "filename": txt_path.name,
                })

    # YAML/JSON metadata (excluding workflow.json itself and agent output)
    for yaml_path in workflow_dir.glob("*.yaml"):
        if not is_excluded(yaml_path):
            materials.append({
                "path": str(yaml_path),
                "material_type": "metadata",
                "filename": yaml_path.name,
            })

    for yaml_path in workflow_dir.glob("*.yml"):
        if not is_excluded(yaml_path):
            materials.append({
                "path": str(yaml_path),
                "material_type": "metadata",
                "filename": yaml_path.name,
            })

    return materials


def extract_task_signatures_for_llm(
    workflow_path: str | Path,
    max_examples: int = 3,
) -> Tuple[List[TaskSignature], str, dict[str, dict]]:
    """
    Extract task signatures using token frequency analysis for LLM consumption.

    This is the preferred method for getting task information - it uses
    domain-agnostic token frequency analysis instead of hard-coded patterns.
    The LLM interprets the semantic meaning of tokens.

    Args:
        workflow_path: Path to workflow.json file
        max_examples: Maximum representative examples per task type

    Returns:
        Tuple of:
        - List[TaskSignature]: Structured signature objects
        - str: Formatted text for LLM prompt
        - dict[str, dict]: Simplified task_info dict for backward compatibility
    """
    workflow_path = Path(workflow_path)

    with open(workflow_path) as f:
        workflow = json.load(f)

    # Use the new extractor
    extractor = WorkflowExtractor(max_examples=max_examples)
    signatures = extractor.extract(workflow)

    # Format for LLM
    formatted = format_all_signatures_for_llm(signatures)

    # Create backward-compatible task_info dict
    task_info = {}
    for sig in signatures:
        task_info[sig.task_type] = {
            "executable": sig.executable,
            "instance_count": sig.instance_count,
            "universal_tokens": sig.universal_tokens,
            "common_tokens": sig.common_tokens,
            "arg_count_range": (sig.arg_count_min, sig.arg_count_max, sig.arg_count_mode),
            "has_stdout": sig.has_stdout,
        }

    return signatures, formatted, task_info
