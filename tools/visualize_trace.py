#!/usr/bin/env python3
"""
Visualize workflow profiler trace logs as a dependency graph.

Parses trace logs and generates Graphviz DOT files showing LLM call
dependencies across phases.
"""

import re
import sys
from pathlib import Path
from collections import defaultdict
from datetime import datetime


def parse_trace_log(log_path: Path) -> list[dict]:
    """Parse trace log and extract LLM calls with timestamps and contexts."""
    calls = []

    # Pattern: [HH:MM:SS] LLM CALL (Chat) [context]
    pattern = re.compile(r'\[(\d{2}:\d{2}:\d{2})\] LLM CALL \(Chat\) \[([^\]]+)\]')

    with open(log_path) as f:
        for line in f:
            match = pattern.search(line)
            if match:
                timestamp_str, context = match.groups()
                # Parse context: phase/operation[:task]
                parts = context.split('/')
                phase = parts[0]
                operation = parts[1] if len(parts) > 1 else ""

                # Extract task from operation if present (e.g., "search_query:alignment_to_reference")
                task = None
                if ':' in operation:
                    operation, task = operation.split(':', 1)

                calls.append({
                    'timestamp': timestamp_str,
                    'phase': phase,
                    'operation': operation,
                    'task': task,
                    'context': context,
                })

    return calls


def detect_runs(calls: list[dict]) -> list[list[dict]]:
    """Split calls into separate runs based on describe phase restarts."""
    runs = []
    current_run = []

    for call in calls:
        if call['phase'] == 'describe' and call['operation'] == 'workflow_analysis':
            if current_run:
                runs.append(current_run)
            current_run = [call]
        else:
            current_run.append(call)

    if current_run:
        runs.append(current_run)

    return runs


def generate_dot(calls: list[dict], title: str = "Workflow Profiler Execution") -> str:
    """Generate Graphviz DOT representation of the call graph."""
    lines = []
    lines.append('digraph workflow_profiler {')
    lines.append('    rankdir=TB;')
    lines.append('    node [shape=box, style=filled, fontname="Arial", fontsize=10];')
    lines.append('    edge [fontname="Arial", fontsize=8];')
    lines.append(f'    labelloc="t";')
    lines.append(f'    label="{title}";')
    lines.append('    fontsize=14;')
    lines.append('')

    # Define phase colors
    phase_colors = {
        'describe': '#a8d5ba',  # green
        'gather': '#ffd699',     # orange
        'synthesize': '#99ccff', # blue
        'verify': '#ffb3b3',     # red
        'decide': '#d9b3ff',     # purple
    }

    # Create subgraphs for each phase
    phase_nodes = defaultdict(list)
    node_ids = {}

    for i, call in enumerate(calls):
        node_id = f"n{i}"
        node_ids[i] = node_id
        phase_nodes[call['phase']].append((i, call))

    # Create phase clusters
    for phase, nodes in phase_nodes.items():
        color = phase_colors.get(phase, '#ffffff')
        lines.append(f'    subgraph cluster_{phase} {{')
        lines.append(f'        label="{phase.upper()}";')
        lines.append(f'        style=filled;')
        lines.append(f'        fillcolor="{color}40";')  # 40 = 25% opacity
        lines.append(f'        color="{color}";')
        lines.append('')

        for i, call in nodes:
            node_id = node_ids[i]
            label = call['operation']
            if call['task']:
                # Shorten long task names
                task = call['task']
                if len(task) > 20:
                    task = task[:17] + "..."
                label = f"{label}\\n{task}"

            lines.append(f'        {node_id} [label="{label}", fillcolor="{color}"];')

        lines.append('    }')
        lines.append('')

    # Create edges based on dependencies
    lines.append('    // Dependencies')

    # Track which tasks have been processed in each phase
    task_phase_nodes = defaultdict(dict)  # task -> {phase: [node_indices]}

    for i, call in enumerate(calls):
        task = call['task'] or 'global'
        if task not in task_phase_nodes[call['phase']]:
            task_phase_nodes[call['phase']][task] = []
        task_phase_nodes[call['phase']][task].append(i)

    # Define phase order for dependencies
    phase_order = ['describe', 'gather', 'synthesize', 'verify', 'decide']

    # describe -> gather (all gather nodes depend on describe)
    describe_nodes = phase_nodes.get('describe', [])
    if describe_nodes:
        describe_idx = describe_nodes[0][0]
        for i, call in phase_nodes.get('gather', []):
            # Only material_analysis depends directly on describe
            if call['operation'] == 'material_analysis':
                lines.append(f'    {node_ids[describe_idx]} -> {node_ids[i]};')
            elif call['operation'] == 'search_query':
                # search_query also depends on describe
                lines.append(f'    {node_ids[describe_idx]} -> {node_ids[i]} [style=dashed, color=gray];')

    # gather -> synthesize (per task)
    for task, gather_indices in task_phase_nodes['gather'].items():
        if task in task_phase_nodes['synthesize']:
            for synth_idx in task_phase_nodes['synthesize'][task]:
                # Find the search_query for this task
                for gather_idx in gather_indices:
                    if calls[gather_idx]['operation'] == 'search_query':
                        lines.append(f'    {node_ids[gather_idx]} -> {node_ids[synth_idx]};')

    # synthesize -> verify (per task)
    for task, synth_indices in task_phase_nodes['synthesize'].items():
        if task in task_phase_nodes['verify']:
            for synth_idx in synth_indices:
                for verify_idx in task_phase_nodes['verify'][task]:
                    lines.append(f'    {node_ids[synth_idx]} -> {node_ids[verify_idx]};')

    # verify -> decide (all verify nodes feed into decide)
    decide_nodes = phase_nodes.get('decide', [])
    if decide_nodes:
        decide_idx = decide_nodes[0][0]
        # Connect only the last verify node per task to reduce clutter
        for task, verify_indices in task_phase_nodes['verify'].items():
            if verify_indices:
                last_verify = max(verify_indices)
                lines.append(f'    {node_ids[last_verify]} -> {node_ids[decide_idx]};')

    lines.append('}')

    return '\n'.join(lines)


def main():
    if len(sys.argv) < 2:
        print("Usage: visualize_trace.py <trace_log_path> [output_format]")
        print("  output_format: dot (default), svg, png, pdf")
        sys.exit(1)

    log_path = Path(sys.argv[1])
    output_format = sys.argv[2] if len(sys.argv) > 2 else 'dot'

    if not log_path.exists():
        print(f"Error: {log_path} not found")
        sys.exit(1)

    print(f"Parsing trace log: {log_path}")
    calls = parse_trace_log(log_path)
    print(f"Found {len(calls)} LLM calls")

    # Detect separate runs
    runs = detect_runs(calls)
    print(f"Detected {len(runs)} run(s)")

    # Use the last complete run
    if runs:
        last_run = runs[-1]
        print(f"Using last run with {len(last_run)} calls")

        # Generate DOT
        dot_content = generate_dot(last_run, f"Workflow Profiler - {log_path.stem}")

        # Output
        output_base = log_path.with_suffix('')
        dot_path = output_base.with_suffix('.dot')

        with open(dot_path, 'w') as f:
            f.write(dot_content)
        print(f"DOT file written: {dot_path}")

        # If format is not dot, try to render with graphviz
        if output_format != 'dot':
            try:
                import subprocess
                output_path = output_base.with_suffix(f'.{output_format}')
                result = subprocess.run(
                    ['dot', f'-T{output_format}', str(dot_path), '-o', str(output_path)],
                    capture_output=True,
                    text=True
                )
                if result.returncode == 0:
                    print(f"{output_format.upper()} file written: {output_path}")
                else:
                    print(f"Graphviz error: {result.stderr}")
                    print("Install graphviz: apt install graphviz")
            except FileNotFoundError:
                print(f"Graphviz not found. Install with: apt install graphviz")
                print(f"Then run: dot -T{output_format} {dot_path} -o {output_base}.{output_format}")


if __name__ == '__main__':
    main()
