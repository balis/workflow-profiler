#!/usr/bin/env python3
"""
Test the describe phase in isolation.

Extracts task signatures from a workflow and sends them to the LLM
for semantic interpretation. Writes the response to a file.

Usage:
    python test_describe.py <workflow_path> [output_file]
"""

import sys
import json
from pathlib import Path
from datetime import datetime

from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from workflow_profiler.parser import parse_workflow, extract_task_types, compute_graph_metrics, extract_task_signatures_for_llm
from workflow_profiler.prompts import WORKFLOW_DESCRIPTION_PROMPT
from workflow_profiler.config import DEFAULT_MODEL, GOOGLE_API_KEY


def generate_markdown_report(parsed: dict, metadata: dict, graph_metrics, task_types: dict) -> str:
    """Generate a human-readable markdown report from the LLM response."""
    lines = []

    workflow_name = metadata.get("name", "unknown")
    lines.append(f"# Workflow Description: {workflow_name}")
    lines.append("")
    lines.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("")

    # Domain and purpose
    domain = parsed.get("domain", "unknown")
    purpose = parsed.get("workflow_purpose", "Not determined")
    lines.append(f"## Overview")
    lines.append("")
    lines.append(f"**Domain:** {domain}")
    lines.append("")
    lines.append(f"**Purpose:** {purpose}")
    lines.append("")

    # Workflow metrics
    lines.append("## Workflow Metrics")
    lines.append("")
    lines.append("| Metric | Value |")
    lines.append("|--------|-------|")
    lines.append(f"| Total Tasks | {graph_metrics.total_tasks} |")
    lines.append(f"| Unique Task Types | {len(task_types)} |")
    lines.append(f"| Max Parallelism | {graph_metrics.max_parallelism} |")
    lines.append(f"| Critical Path Length | {graph_metrics.critical_path_length} |")
    lines.append("")

    # Pipeline stages
    stages = parsed.get("pipeline_stages", [])
    if stages:
        lines.append("## Pipeline Stages")
        lines.append("")
        for i, stage in enumerate(stages, 1):
            stage_name = stage.get("stage_name", f"Stage {i}")
            description = stage.get("description", "")
            tasks = stage.get("tasks_in_stage", [])
            lines.append(f"### {i}. {stage_name}")
            lines.append("")
            lines.append(f"{description}")
            lines.append("")
            if tasks:
                lines.append(f"**Tasks:** {', '.join(tasks)}")
                lines.append("")

    # Task descriptions
    task_descs = parsed.get("task_descriptions", {})
    if task_descs:
        lines.append("## Task Descriptions")
        lines.append("")

        # Summary table
        lines.append("### Summary")
        lines.append("")
        lines.append("| Task | Software | Function | CPU | Memory | I/O | Parallelizable |")
        lines.append("|------|----------|----------|-----|--------|-----|----------------|")
        for task_name, desc in task_descs.items():
            software = desc.get("software", "?")
            function = desc.get("function", "?")
            chars = desc.get("expected_characteristics", {})
            cpu = chars.get("cpu_intensity", "?")
            mem = chars.get("memory_intensity", "?")
            io = chars.get("io_intensity", "?")
            parallel = "Yes" if chars.get("is_parallelizable") else "No"
            lines.append(f"| {task_name} | {software} | {function} | {cpu} | {mem} | {io} | {parallel} |")
        lines.append("")

        # Detailed descriptions
        lines.append("### Details")
        lines.append("")
        for task_name, desc in task_descs.items():
            software = desc.get("software", "?")
            function = desc.get("function", "?")
            description = desc.get("description", "")
            chars = desc.get("expected_characteristics", {})
            hints = desc.get("resource_hints", [])
            keywords = desc.get("search_keywords", [])

            lines.append(f"#### {task_name}")
            lines.append("")
            lines.append(f"**Software:** {software} / {function}")
            lines.append("")
            lines.append(f"**Description:** {description}")
            lines.append("")
            lines.append("**Resource Characteristics:**")
            lines.append(f"- CPU: {chars.get('cpu_intensity', '?')}")
            lines.append(f"- Memory: {chars.get('memory_intensity', '?')}")
            lines.append(f"- I/O: {chars.get('io_intensity', '?')}")
            lines.append(f"- Parallelizable: {'Yes' if chars.get('is_parallelizable') else 'No'}")
            lines.append("")
            if hints:
                lines.append(f"**Resource Hints:** {', '.join(hints)}")
                lines.append("")
            if keywords:
                lines.append(f"**Search Keywords:** {', '.join(keywords)}")
                lines.append("")

    # Workflow characteristics
    chars = parsed.get("workflow_characteristics", {})
    if chars:
        lines.append("## Workflow Characteristics")
        lines.append("")
        lines.append(f"- **Dominant Resource:** {chars.get('dominant_resource', 'unknown')}")
        lines.append(f"- **Embarrassingly Parallel:** {'Yes' if chars.get('is_embarrassingly_parallel') else 'No'}")
        bottlenecks = chars.get("bottleneck_tasks", [])
        if bottlenecks:
            lines.append(f"- **Potential Bottlenecks:** {', '.join(bottlenecks)}")
        notes = chars.get("notes", "")
        if notes:
            lines.append("")
            lines.append(f"**Notes:** {notes}")
        lines.append("")

    return "\n".join(lines)


def test_describe(workflow_path: str, output_file: str = None) -> dict:
    """
    Test the describe phase in isolation.

    Args:
        workflow_path: Path to workflow.json
        output_file: Optional output file for results (default: <workflow_dir>/describe_test.json)

    Returns:
        The parsed LLM response
    """
    workflow_path = Path(workflow_path)

    if not workflow_path.exists():
        raise FileNotFoundError(f"Workflow not found: {workflow_path}")

    # Default output file
    if output_file is None:
        output_file = workflow_path.parent / "describe_test.json"
    else:
        output_file = Path(output_file)

    print(f"Testing describe phase on: {workflow_path}")
    print("-" * 60)

    # Step 1: Parse workflow and compute metrics
    print("1. Parsing workflow...")
    graph, metadata = parse_workflow(workflow_path)
    task_types = extract_task_types(graph)
    graph_metrics = compute_graph_metrics(graph)

    print(f"   - Total tasks: {graph_metrics.total_tasks}")
    print(f"   - Unique task types: {len(task_types)}")
    print(f"   - Max parallelism: {graph_metrics.max_parallelism}")

    # Step 2: Extract task signatures
    print("\n2. Extracting task signatures...")
    signatures, formatted_signatures, task_info = extract_task_signatures_for_llm(
        workflow_path, max_examples=3
    )
    print(f"   - Extracted {len(signatures)} task signatures")
    for sig in signatures[:5]:
        print(f"     • {sig.task_type}: {sig.instance_count} instances")
    if len(signatures) > 5:
        print(f"     ... and {len(signatures) - 5} more")

    # Step 3: Build the prompt
    print("\n3. Building LLM prompt...")
    prompt = WORKFLOW_DESCRIPTION_PROMPT.format(
        workflow_name=metadata.get("name", "unknown"),
        total_tasks=graph_metrics.total_tasks,
        num_task_types=len(task_types),
        max_parallelism=graph_metrics.max_parallelism,
        critical_path=graph_metrics.critical_path_length,
        task_signatures_formatted=formatted_signatures,
    )

    prompt_tokens = len(prompt.split())
    print(f"   - Prompt length: ~{prompt_tokens} words")

    # Step 4: Call LLM
    print("\n4. Calling LLM...")
    llm = ChatGoogleGenerativeAI(
        model=DEFAULT_MODEL,
        google_api_key=GOOGLE_API_KEY,
        max_output_tokens=4096,
    )

    response = llm.invoke([HumanMessage(content=prompt)])
    raw_response = response.content

    print(f"   - Response length: {len(raw_response)} chars")

    # Step 5: Parse JSON response
    print("\n5. Parsing response...")

    # Extract JSON from response
    parsed = None
    if "```json" in raw_response:
        start = raw_response.find("```json") + 7
        end = raw_response.find("```", start)
        if end > start:
            json_str = raw_response[start:end].strip()
            try:
                parsed = json.loads(json_str)
            except json.JSONDecodeError as e:
                print(f"   - JSON parse error: {e}")
    elif "```" in raw_response:
        start = raw_response.find("```") + 3
        end = raw_response.find("```", start)
        if end > start:
            json_str = raw_response[start:end].strip()
            try:
                parsed = json.loads(json_str)
            except json.JSONDecodeError:
                pass

    if parsed is None:
        try:
            parsed = json.loads(raw_response.strip())
        except json.JSONDecodeError:
            parsed = {"error": "Failed to parse JSON", "raw_response": raw_response}

    # Step 6: Save results
    print(f"\n6. Saving results...")

    result = {
        "timestamp": datetime.now().isoformat(),
        "workflow_path": str(workflow_path),
        "workflow_name": metadata.get("name", "unknown"),
        "metrics": {
            "total_tasks": graph_metrics.total_tasks,
            "unique_task_types": len(task_types),
            "max_parallelism": graph_metrics.max_parallelism,
            "critical_path_length": graph_metrics.critical_path_length,
        },
        "task_types_found": list(task_types.keys()),
        "prompt_length_words": prompt_tokens,
        "llm_response": parsed,
        "raw_response": raw_response,
    }

    # Save JSON
    with open(output_file, "w") as f:
        json.dump(result, f, indent=2)
    print(f"   - JSON: {output_file}")

    # Save markdown report
    md_file = output_file.with_suffix(".md")
    md_content = generate_markdown_report(parsed, metadata, graph_metrics, task_types)
    with open(md_file, "w") as f:
        f.write(md_content)
    print(f"   - Markdown: {md_file}")

    # Print summary
    print("\n" + "=" * 60)
    print("DESCRIBE PHASE RESULTS")
    print("=" * 60)

    if "error" not in parsed:
        print(f"\nDomain: {parsed.get('domain', 'unknown')}")
        print(f"Purpose: {parsed.get('workflow_purpose', 'unknown')[:100]}...")

        task_descs = parsed.get("task_descriptions", {})
        print(f"\nTask Descriptions ({len(task_descs)} tasks):")
        for task_name, desc in list(task_descs.items())[:5]:
            software = desc.get("software", "?")
            function = desc.get("function", "?")
            print(f"  • {task_name}: {software} / {function}")
        if len(task_descs) > 5:
            print(f"  ... and {len(task_descs) - 5} more")

        chars = parsed.get("workflow_characteristics", {})
        print(f"\nWorkflow Characteristics:")
        print(f"  - Dominant resource: {chars.get('dominant_resource', '?')}")
        print(f"  - Embarrassingly parallel: {chars.get('is_embarrassingly_parallel', '?')}")
        print(f"  - Bottlenecks: {chars.get('bottleneck_tasks', [])}")
    else:
        print(f"\nError: {parsed.get('error')}")
        print(f"Raw response preview: {raw_response[:500]}...")

    print(f"\nFull results saved to: {output_file}")

    return parsed


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python test_describe.py <workflow_path> [output_file]")
        sys.exit(1)

    workflow_path = sys.argv[1]
    output_file = sys.argv[2] if len(sys.argv) > 2 else None

    try:
        test_describe(workflow_path, output_file)
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
