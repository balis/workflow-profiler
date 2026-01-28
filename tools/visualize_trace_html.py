#!/usr/bin/env python3
"""
Visualize workflow profiler trace logs as an interactive HTML graph.

Uses viz.js (Graphviz compiled to WebAssembly) for browser-based rendering.
No local Graphviz installation required.
"""

import re
import sys
from pathlib import Path
from collections import defaultdict


HTML_TEMPLATE = '''<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Workflow Profiler Trace Visualization</title>
    <script src="https://unpkg.com/@viz-js/viz@3.2.4/lib/viz-standalone.js"></script>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            margin: 0;
            padding: 20px;
            background: #f5f5f5;
        }}
        h1 {{
            color: #333;
            margin-bottom: 10px;
        }}
        .stats {{
            color: #666;
            margin-bottom: 20px;
        }}
        .legend {{
            display: flex;
            gap: 20px;
            margin-bottom: 20px;
            flex-wrap: wrap;
        }}
        .legend-item {{
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        .legend-color {{
            width: 20px;
            height: 20px;
            border-radius: 4px;
        }}
        #graph-container {{
            background: white;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
            padding: 20px;
            overflow: auto;
        }}
        #graph {{
            min-width: 100%;
        }}
        .controls {{
            margin-bottom: 20px;
        }}
        button {{
            padding: 8px 16px;
            margin-right: 10px;
            cursor: pointer;
            border: 1px solid #ddd;
            border-radius: 4px;
            background: white;
        }}
        button:hover {{
            background: #f0f0f0;
        }}
    </style>
</head>
<body>
    <h1>Workflow Profiler Trace Visualization</h1>
    <div class="stats">{stats}</div>

    <div class="legend">
        <div class="legend-item">
            <div class="legend-color" style="background: #a8d5ba;"></div>
            <span>DESCRIBE</span>
        </div>
        <div class="legend-item">
            <div class="legend-color" style="background: #ffd699;"></div>
            <span>GATHER</span>
        </div>
        <div class="legend-item">
            <div class="legend-color" style="background: #99ccff;"></div>
            <span>SYNTHESIZE</span>
        </div>
        <div class="legend-item">
            <div class="legend-color" style="background: #ffb3b3;"></div>
            <span>VERIFY</span>
        </div>
        <div class="legend-item">
            <div class="legend-color" style="background: #d9b3ff;"></div>
            <span>DECIDE</span>
        </div>
    </div>

    <div class="controls">
        <button onclick="zoomIn()">Zoom In</button>
        <button onclick="zoomOut()">Zoom Out</button>
        <button onclick="resetZoom()">Reset</button>
        <button onclick="downloadSVG()">Download SVG</button>
    </div>

    <div id="graph-container">
        <div id="graph"></div>
    </div>

    <script>
        const dotSource = `{dot_content}`;

        let currentScale = 1;
        let svgElement = null;

        Viz.instance().then(function(viz) {{
            const svg = viz.renderSVGElement(dotSource);
            svg.id = 'graph-svg';
            document.getElementById('graph').appendChild(svg);
            svgElement = svg;

            // Make SVG responsive
            svg.removeAttribute('width');
            svg.removeAttribute('height');
            svg.style.width = '100%';
            svg.style.maxHeight = '80vh';
        }});

        function zoomIn() {{
            currentScale *= 1.2;
            applyZoom();
        }}

        function zoomOut() {{
            currentScale /= 1.2;
            applyZoom();
        }}

        function resetZoom() {{
            currentScale = 1;
            applyZoom();
        }}

        function applyZoom() {{
            if (svgElement) {{
                svgElement.style.transform = `scale(${{currentScale}})`;
                svgElement.style.transformOrigin = 'top left';
            }}
        }}

        function downloadSVG() {{
            if (svgElement) {{
                const svgData = new XMLSerializer().serializeToString(svgElement);
                const blob = new Blob([svgData], {{type: 'image/svg+xml'}});
                const url = URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = 'workflow_profiler_trace.svg';
                a.click();
                URL.revokeObjectURL(url);
            }}
        }}
    </script>
</body>
</html>
'''


def parse_trace_log(log_path: Path) -> list[dict]:
    """Parse trace log and extract LLM calls with timestamps and contexts."""
    calls = []
    pattern = re.compile(r'\[(\d{2}:\d{2}:\d{2})\] LLM CALL \(Chat\) \[([^\]]+)\]')

    with open(log_path) as f:
        for line in f:
            match = pattern.search(line)
            if match:
                timestamp_str, context = match.groups()
                parts = context.split('/')
                phase = parts[0]
                operation = parts[1] if len(parts) > 1 else ""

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

    phase_colors = {
        'describe': '#a8d5ba',
        'gather': '#ffd699',
        'synthesize': '#99ccff',
        'verify': '#ffb3b3',
        'decide': '#d9b3ff',
    }

    phase_nodes = defaultdict(list)
    node_ids = {}

    for i, call in enumerate(calls):
        node_id = f"n{i}"
        node_ids[i] = node_id
        phase_nodes[call['phase']].append((i, call))

    for phase, nodes in phase_nodes.items():
        color = phase_colors.get(phase, '#ffffff')
        lines.append(f'    subgraph cluster_{phase} {{')
        lines.append(f'        label="{phase.upper()}";')
        lines.append(f'        style=filled;')
        lines.append(f'        fillcolor="{color}40";')
        lines.append(f'        color="{color}";')
        lines.append('')

        for i, call in nodes:
            node_id = node_ids[i]
            label = call['operation']
            if call['task']:
                task = call['task']
                if len(task) > 20:
                    task = task[:17] + "..."
                label = f"{label}\\n{task}"

            lines.append(f'        {node_id} [label="{label}", fillcolor="{color}"];')

        lines.append('    }')
        lines.append('')

    lines.append('    // Dependencies')

    task_phase_nodes = defaultdict(dict)
    for i, call in enumerate(calls):
        task = call['task'] or 'global'
        if task not in task_phase_nodes[call['phase']]:
            task_phase_nodes[call['phase']][task] = []
        task_phase_nodes[call['phase']][task].append(i)

    describe_nodes = phase_nodes.get('describe', [])
    if describe_nodes:
        describe_idx = describe_nodes[0][0]
        for i, call in phase_nodes.get('gather', []):
            if call['operation'] == 'material_analysis':
                lines.append(f'    {node_ids[describe_idx]} -> {node_ids[i]};')
            elif call['operation'] == 'search_query':
                lines.append(f'    {node_ids[describe_idx]} -> {node_ids[i]} [style=dashed, color=gray];')

    for task, gather_indices in task_phase_nodes['gather'].items():
        if task in task_phase_nodes['synthesize']:
            for synth_idx in task_phase_nodes['synthesize'][task]:
                for gather_idx in gather_indices:
                    if calls[gather_idx]['operation'] == 'search_query':
                        lines.append(f'    {node_ids[gather_idx]} -> {node_ids[synth_idx]};')

    for task, synth_indices in task_phase_nodes['synthesize'].items():
        if task in task_phase_nodes['verify']:
            for synth_idx in synth_indices:
                for verify_idx in task_phase_nodes['verify'][task]:
                    lines.append(f'    {node_ids[synth_idx]} -> {node_ids[verify_idx]};')

    decide_nodes = phase_nodes.get('decide', [])
    if decide_nodes:
        decide_idx = decide_nodes[0][0]
        for task, verify_indices in task_phase_nodes['verify'].items():
            if verify_indices:
                last_verify = max(verify_indices)
                lines.append(f'    {node_ids[last_verify]} -> {node_ids[decide_idx]};')

    lines.append('}')

    return '\n'.join(lines)


def main():
    if len(sys.argv) < 2:
        print("Usage: visualize_trace_html.py <trace_log_path>")
        sys.exit(1)

    log_path = Path(sys.argv[1])

    if not log_path.exists():
        print(f"Error: {log_path} not found")
        sys.exit(1)

    print(f"Parsing trace log: {log_path}")
    calls = parse_trace_log(log_path)
    print(f"Found {len(calls)} LLM calls")

    runs = detect_runs(calls)
    print(f"Detected {len(runs)} run(s)")

    if runs:
        last_run = runs[-1]
        print(f"Using last run with {len(last_run)} calls")

        # Count by phase
        phase_counts = defaultdict(int)
        for call in last_run:
            phase_counts[call['phase']] += 1

        stats = f"{len(last_run)} LLM calls: " + ", ".join(
            f"{phase}: {count}" for phase, count in sorted(phase_counts.items())
        )

        dot_content = generate_dot(last_run, f"Workflow Profiler Trace")

        # Escape for JavaScript
        dot_escaped = dot_content.replace('\\', '\\\\').replace('`', '\\`').replace('$', '\\$')

        html_content = HTML_TEMPLATE.format(
            stats=stats,
            dot_content=dot_escaped
        )

        output_path = log_path.with_suffix('.html')
        with open(output_path, 'w') as f:
            f.write(html_content)
        print(f"HTML file written: {output_path}")
        print(f"Open in browser to view the interactive graph")


if __name__ == '__main__':
    main()
