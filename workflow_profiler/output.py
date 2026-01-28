"""Output formatters for Workflow Profiler agent - YAML and Markdown reports."""

from datetime import datetime
from pathlib import Path
from typing import Optional
import yaml


def generate_yaml_output(report: dict, output_path: Optional[str | Path] = None) -> str:
    """
    Generate machine-readable YAML output.

    Args:
        report: Final report from agent
        output_path: Optional path to save YAML file

    Returns:
        YAML string
    """
    # Clean up report for YAML serialization
    yaml_data = {
        "workflow_profiler_report": {
            "version": "1.0",
            "generated_at": datetime.now().isoformat(),
            "workflow": {
                "name": report.get("workflow_name", "unknown"),
                "domain": report.get("domain", "unknown"),
                "total_tasks": report.get("total_tasks", 0),
                "unique_task_types": report.get("unique_task_types", 0),
                "max_parallelism": report.get("max_parallelism", 0),
                "critical_path_length": report.get("critical_path_length", 0),
            },
            "recommendations": {},
            "profiles": {},
        }
    }

    # Add recommendations
    for task_type, rec in report.get("recommendations", {}).items():
        if isinstance(rec, dict):
            yaml_data["workflow_profiler_report"]["recommendations"][task_type] = {
                "cpu_request": rec.get("cpu_request", "500m"),
                "cpu_limit": rec.get("cpu_limit", "2000m"),
                "memory_request": rec.get("memory_request", "1Gi"),
                "memory_limit": rec.get("memory_limit", "4Gi"),
                "confidence": rec.get("confidence", 0.0),
                "rationale": rec.get("rationale", ""),
            }

    # Add profiles summary
    for task_type, profile in report.get("profiles", {}).items():
        if isinstance(profile, dict):
            yaml_data["workflow_profiler_report"]["profiles"][task_type] = {
                "category": profile.get("category", "unknown"),
                "cpu_util": profile.get("cpu_util"),
                "memory_mb": profile.get("memory_mb"),
                "io_pattern": profile.get("io_pattern"),
                "confidence": profile.get("overall_confidence", 0.0),
            }

    # Add workflow summary if present
    if "workflow_summary" in report:
        yaml_data["workflow_profiler_report"]["summary"] = report["workflow_summary"]

    yaml_str = yaml.dump(yaml_data, default_flow_style=False, sort_keys=False)

    if output_path:
        output_path = Path(output_path)
        output_path.write_text(yaml_str)

    return yaml_str


def generate_markdown_report(report: dict, output_path: Optional[str | Path] = None) -> str:
    """
    Generate human-readable Markdown report.

    Args:
        report: Final report from agent
        output_path: Optional path to save Markdown file

    Returns:
        Markdown string
    """
    lines = []

    # Header
    workflow_name = report.get("workflow_name", "Unknown Workflow")
    lines.append(f"# Workflow Profiler Analysis Report: {workflow_name}")
    lines.append("")
    lines.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("")

    # Workflow Overview
    lines.append("## Workflow Overview")
    lines.append("")
    lines.append(f"| Property | Value |")
    lines.append(f"|----------|-------|")
    lines.append(f"| Domain | {report.get('domain', 'unknown')} |")
    lines.append(f"| Total Tasks | {report.get('total_tasks', 0)} |")
    lines.append(f"| Unique Task Types | {report.get('unique_task_types', 0)} |")
    lines.append(f"| Max Parallelism | {report.get('max_parallelism', 0)} |")
    lines.append(f"| Critical Path Length | {report.get('critical_path_length', 0)} |")
    lines.append("")

    # Resource Recommendations
    lines.append("## Resource Recommendations")
    lines.append("")
    lines.append("The following resource requests and limits are recommended for each task type:")
    lines.append("")

    recommendations = report.get("recommendations", {})

    if recommendations:
        # Summary table
        lines.append("### Summary Table")
        lines.append("")
        lines.append("| Task Type | CPU Request | CPU Limit | Memory Request | Memory Limit | Confidence |")
        lines.append("|-----------|-------------|-----------|----------------|--------------|------------|")

        for task_type, rec in sorted(recommendations.items()):
            if isinstance(rec, dict):
                confidence = rec.get("confidence", 0.0)
                confidence_str = f"{confidence:.0%}" if isinstance(confidence, float) else str(confidence)
                lines.append(
                    f"| {task_type} | {rec.get('cpu_request', '-')} | {rec.get('cpu_limit', '-')} | "
                    f"{rec.get('memory_request', '-')} | {rec.get('memory_limit', '-')} | {confidence_str} |"
                )

        lines.append("")

        # Detailed recommendations
        lines.append("### Detailed Recommendations")
        lines.append("")

        for task_type, rec in sorted(recommendations.items()):
            if isinstance(rec, dict):
                lines.append(f"#### {task_type}")
                lines.append("")
                lines.append(f"- **CPU Request:** {rec.get('cpu_request', 'N/A')}")
                lines.append(f"- **CPU Limit:** {rec.get('cpu_limit', 'N/A')}")
                lines.append(f"- **Memory Request:** {rec.get('memory_request', 'N/A')}")
                lines.append(f"- **Memory Limit:** {rec.get('memory_limit', 'N/A')}")

                confidence = rec.get("confidence", 0.0)
                if isinstance(confidence, float):
                    lines.append(f"- **Confidence:** {confidence:.0%}")

                if rec.get("rationale"):
                    lines.append(f"- **Rationale:** {rec.get('rationale')}")

                if rec.get("warnings"):
                    lines.append("")
                    lines.append("**Warnings:**")
                    for warning in rec.get("warnings", []):
                        lines.append(f"- {warning}")

                if rec.get("sources"):
                    lines.append("")
                    lines.append("**Evidence Sources:**")
                    for source in rec.get("sources", []):
                        lines.append(f"- {source}")

                lines.append("")

    else:
        lines.append("*No recommendations generated.*")
        lines.append("")

    # Task Profiles
    lines.append("## Task Profiles")
    lines.append("")
    lines.append("Resource profiles determined through research and analysis:")
    lines.append("")

    profiles = report.get("profiles", {})

    if profiles:
        for task_type, profile in sorted(profiles.items()):
            if isinstance(profile, dict):
                lines.append(f"### {task_type}")
                lines.append("")

                category = profile.get("category", "unknown")
                lines.append(f"**Category:** {category}")
                lines.append("")

                # Resource characteristics
                lines.append("| Metric | Value | Confidence |")
                lines.append("|--------|-------|------------|")

                cpu_util = profile.get("cpu_util")
                if cpu_util is not None:
                    cpu_conf = profile.get("cpu_util_confidence", 0.0)
                    lines.append(f"| CPU Utilization | {cpu_util:.0%} | {cpu_conf:.0%} |")

                memory_mb = profile.get("memory_mb")
                if memory_mb is not None:
                    mem_conf = profile.get("memory_confidence", 0.0)
                    lines.append(f"| Memory | {memory_mb:.0f} MB | {mem_conf:.0%} |")

                io_pattern = profile.get("io_pattern")
                if io_pattern:
                    lines.append(f"| I/O Pattern | {io_pattern} | - |")

                lines.append("")

                # Tool identification
                tool = profile.get("tool_identified")
                if tool:
                    lines.append(f"**Identified Tool:** {tool}")
                    lines.append("")

                # Description
                desc = profile.get("description") or profile.get("reasoning")
                if desc:
                    lines.append(f"**Analysis:** {desc}")
                    lines.append("")

                # Sources
                sources = profile.get("sources", [])
                if sources:
                    lines.append("**Sources:**")
                    for source in sources[:5]:  # Limit to 5 sources
                        lines.append(f"- {source}")
                    lines.append("")

                # Warnings
                warnings = profile.get("warnings", [])
                if warnings:
                    lines.append("**Warnings:**")
                    for warning in warnings:
                        lines.append(f"- {warning}")
                    lines.append("")

    else:
        lines.append("*No profiles generated.*")
        lines.append("")

    # Workflow Summary
    summary = report.get("workflow_summary", {})
    if summary and not summary.get("error"):
        lines.append("## Workflow Resource Summary")
        lines.append("")

        if summary.get("total_cpu_at_peak"):
            lines.append(f"- **Total CPU at Peak:** {summary['total_cpu_at_peak']}")
        if summary.get("total_memory_at_peak"):
            lines.append(f"- **Total Memory at Peak:** {summary['total_memory_at_peak']}")
        if summary.get("resource_efficiency_notes"):
            lines.append(f"- **Notes:** {summary['resource_efficiency_notes']}")

        bottlenecks = summary.get("key_bottlenecks", [])
        if bottlenecks:
            lines.append("")
            lines.append("**Potential Bottlenecks:**")
            for b in bottlenecks:
                lines.append(f"- {b}")

        monitoring = summary.get("monitoring_suggestions", [])
        if monitoring:
            lines.append("")
            lines.append("**Monitoring Suggestions:**")
            for m in monitoring:
                lines.append(f"- {m}")

        lines.append("")

    # Warnings and Caveats
    lines.append("## Important Notes")
    lines.append("")
    lines.append("- Resource recommendations are estimates based on available information.")
    lines.append("- Actual resource usage may vary depending on input data size and cluster configuration.")
    lines.append("- Low confidence recommendations should be validated through profiling.")
    lines.append("- Memory limits should include headroom for data loading and temporary buffers.")
    lines.append("")

    # Analysis Trace (optional, for debugging)
    reasoning_trace = report.get("reasoning_trace", [])
    if reasoning_trace:
        lines.append("## Analysis Trace")
        lines.append("")
        lines.append("<details>")
        lines.append("<summary>Click to expand reasoning trace</summary>")
        lines.append("")
        lines.append("```")
        for step in reasoning_trace:
            timestamp = step.get("timestamp", "")
            step_name = step.get("step", "")
            details = {k: v for k, v in step.items() if k not in ("timestamp", "step")}
            lines.append(f"[{timestamp}] {step_name}: {details}")
        lines.append("```")
        lines.append("")
        lines.append("</details>")
        lines.append("")

    md_str = "\n".join(lines)

    if output_path:
        output_path = Path(output_path)
        output_path.write_text(md_str)

    return md_str


def generate_outputs(
    report: dict,
    output_dir: str | Path,
    base_name: str = "workflow_profiler_report"
) -> tuple[Path, Path]:
    """
    Generate both YAML and Markdown outputs.

    Args:
        report: Final report from agent
        output_dir: Directory to save outputs
        base_name: Base filename (without extension)

    Returns:
        Tuple of (yaml_path, markdown_path)
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    yaml_path = output_dir / f"{base_name}.yaml"
    md_path = output_dir / f"{base_name}.md"

    generate_yaml_output(report, yaml_path)
    generate_markdown_report(report, md_path)

    return yaml_path, md_path
