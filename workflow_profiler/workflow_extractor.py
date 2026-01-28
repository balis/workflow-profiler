#!/usr/bin/env python3
"""
Workflow Task Signature Extractor

Extracts compact, LLM-ready task signatures from scientific workflow graphs.
Uses pure token frequency analysis - no domain-specific interpretation.

The LLM performs semantic interpretation using its broad training knowledge.
"""

import json
from pathlib import Path
from collections import defaultdict, Counter
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Set, Optional, Any, Tuple


@dataclass
class FilePattern:
    """Summary of file patterns for inputs or outputs."""
    total_count: int
    unique_count: int
    samples: List[str] = field(default_factory=list)
    suffix_groups: Dict[str, int] = field(default_factory=dict)


@dataclass
class TaskSignature:
    """Raw task signature without semantic interpretation."""
    task_type: str
    executable: str
    instance_count: int

    # Argument statistics
    arg_count_min: int
    arg_count_max: int
    arg_count_mode: int

    # Token frequency analysis
    universal_tokens: List[str] = field(default_factory=list)
    common_tokens: List[Tuple[str, int]] = field(default_factory=list)
    variable_token_patterns: List[Dict] = field(default_factory=list)

    # Input/Output files (extracted from signals[])
    input_files: FilePattern = None
    output_files: FilePattern = None

    # Raw examples
    raw_examples: List[Dict[str, Any]] = field(default_factory=list)

    # Stdout/stderr
    has_stdout: bool = False
    stdout_examples: List[str] = field(default_factory=list)


class WorkflowExtractor:
    """
    Extracts task signatures using pure token frequency analysis.
    No semantic interpretation - that's the LLM's job.
    """

    def __init__(self, max_examples: int = 3, max_samples: int = 5):
        self.max_examples = max_examples
        self.max_samples = max_samples

    def extract(self, workflow: Dict[str, Any]) -> List[TaskSignature]:
        """Main extraction entry point."""
        # Build signal index for fast lookup
        self.signals = workflow.get('signals', [])
        self.signal_names = {i: s.get('name', f'<signal_{i}>') for i, s in enumerate(self.signals)}

        grouped = self._group_by_task_type(workflow)

        signatures = []
        for task_type, instances in grouped.items():
            sig = self._analyze_task_group(task_type, instances)
            signatures.append(sig)

        # Sort by instance count (most common first)
        signatures.sort(key=lambda s: -s.instance_count)

        return signatures

    def extract_from_file(self, workflow_path: Path) -> List[TaskSignature]:
        """Extract signatures from a workflow JSON file."""
        with open(workflow_path) as f:
            workflow = json.load(f)
        return self.extract(workflow)

    def _group_by_task_type(self, workflow: Dict) -> Dict[str, List[Dict]]:
        """Group processes by task type (name field)."""
        grouped = defaultdict(list)

        for process in workflow.get('processes', []):
            if 'config' not in process:
                continue
            task_type = process.get('name', 'unknown')
            grouped[task_type].append(process)

        return grouped

    def _analyze_task_group(self, task_type: str, instances: List[Dict]) -> TaskSignature:
        """Analyze all instances of a task type."""

        first = instances[0]
        executor = first.get('config', {}).get('executor', {})
        executable = executor.get('executable', 'unknown')

        # Collect all argument lists and stdouts
        all_args: List[List[str]] = []
        all_stdouts: List[str] = []
        all_input_files: List[List[str]] = []
        all_output_files: List[List[str]] = []

        for inst in instances:
            exec_cfg = inst.get('config', {}).get('executor', {})
            args = exec_cfg.get('args', [])
            # Convert all args to strings
            all_args.append([str(a) for a in args])

            if 'stdout' in exec_cfg:
                all_stdouts.append(exec_cfg['stdout'])

            # Extract actual file names from signals[]
            ins_indices = inst.get('ins', [])
            outs_indices = inst.get('outs', [])

            input_names = [self.signal_names.get(i, f'<signal_{i}>') for i in ins_indices]
            output_names = [self.signal_names.get(i, f'<signal_{i}>') for i in outs_indices]

            all_input_files.append(input_names)
            all_output_files.append(output_names)

        # Compute argument count statistics
        arg_counts = [len(args) for args in all_args]
        arg_count_counter = Counter(arg_counts)

        # Token frequency analysis
        universal, common, variable_patterns = self._analyze_token_frequency(all_args)

        # File pattern analysis
        input_pattern = self._analyze_file_patterns(all_input_files)
        output_pattern = self._analyze_file_patterns(all_output_files)

        # Select diverse examples
        raw_examples = self._select_examples(instances, all_args, all_input_files, all_output_files)

        return TaskSignature(
            task_type=task_type,
            executable=executable,
            instance_count=len(instances),
            arg_count_min=min(arg_counts) if arg_counts else 0,
            arg_count_max=max(arg_counts) if arg_counts else 0,
            arg_count_mode=arg_count_counter.most_common(1)[0][0] if arg_count_counter else 0,
            universal_tokens=universal,
            common_tokens=common,
            variable_token_patterns=variable_patterns,
            input_files=input_pattern,
            output_files=output_pattern,
            raw_examples=raw_examples,
            has_stdout=len(all_stdouts) > 0,
            stdout_examples=all_stdouts[:self.max_samples]
        )

    def _analyze_file_patterns(self, all_files: List[List[str]]) -> FilePattern:
        """Analyze file name patterns across all instances."""
        all_flat = []
        for files in all_files:
            all_flat.extend(files)

        if not all_flat:
            return FilePattern(total_count=0, unique_count=0)

        unique_files = set(all_flat)

        # Group by suffix
        suffix_counts = Counter()
        for f in all_flat:
            if '.' in f:
                suffix = '.' + f.rsplit('.', 1)[-1]
            else:
                suffix = '<no extension>'
            suffix_counts[suffix] += 1

        # Get diverse samples
        samples = []
        seen_suffixes = set()
        for f in sorted(unique_files):
            suffix = '.' + f.rsplit('.', 1)[-1] if '.' in f else '<none>'
            if suffix not in seen_suffixes or len(samples) < self.max_samples:
                samples.append(f)
                seen_suffixes.add(suffix)
            if len(samples) >= self.max_samples:
                break

        return FilePattern(
            total_count=len(all_flat),
            unique_count=len(unique_files),
            samples=samples,
            suffix_groups=dict(suffix_counts.most_common(10))
        )

    def _analyze_token_frequency(
        self,
        all_args: List[List[str]]
    ) -> Tuple[List[str], List[Tuple[str, int]], List[Dict]]:
        """Pure token frequency analysis."""
        n = len(all_args)

        if n == 0:
            return [], [], []

        token_instance_count: Dict[str, int] = defaultdict(int)
        token_positions: Dict[str, Set[int]] = defaultdict(set)

        for args in all_args:
            seen_in_this_instance = set()
            for pos, token in enumerate(args):
                if token not in seen_in_this_instance:
                    token_instance_count[token] += 1
                    seen_in_this_instance.add(token)
                token_positions[token].add(pos)

        universal = []
        common = []
        rare_tokens = []

        for token, count in token_instance_count.items():
            ratio = count / n
            if ratio == 1.0:
                universal.append(token)
            elif ratio > 0.5:
                common.append((token, count))
            else:
                rare_tokens.append((token, count))

        # Sort universal tokens by their typical position
        universal.sort(key=lambda t: min(token_positions[t]))
        common.sort(key=lambda x: -x[1])

        variable_patterns = self._find_variable_patterns(rare_tokens, n)

        return universal, common, variable_patterns

    def _find_variable_patterns(
        self,
        rare_tokens: List[Tuple[str, int]],
        total_instances: int
    ) -> List[Dict]:
        """Group rare tokens by structural similarity."""
        by_prefix: Dict[str, List[str]] = defaultdict(list)
        by_suffix: Dict[str, List[str]] = defaultdict(list)
        ungrouped: List[str] = []

        for token, count in rare_tokens:
            grouped = False

            # Key=value patterns
            if '=' in token:
                key = token.split('=', 1)[0]
                by_prefix[f"{key}=*"].append(token)
                grouped = True

            # File extension patterns
            if not grouped and '.' in token:
                parts = token.rsplit('.', 1)
                if len(parts) == 2 and len(parts[1]) <= 10:
                    by_suffix[f"*.{parts[1]}"].append(token)
                    grouped = True

            if not grouped:
                ungrouped.append(token)

        patterns = []

        for prefix, tokens in sorted(by_prefix.items(), key=lambda x: -len(x[1])):
            if len(tokens) >= 2:
                patterns.append({
                    'pattern': prefix,
                    'count': len(tokens),
                    'samples': tokens[:self.max_samples]
                })

        for suffix, tokens in sorted(by_suffix.items(), key=lambda x: -len(x[1])):
            if len(tokens) >= 2:
                patterns.append({
                    'pattern': suffix,
                    'count': len(tokens),
                    'samples': tokens[:self.max_samples]
                })

        if ungrouped and len(ungrouped) <= 20:
            patterns.append({
                'pattern': '<ungrouped>',
                'count': len(ungrouped),
                'samples': ungrouped[:self.max_samples]
            })
        elif ungrouped:
            patterns.append({
                'pattern': '<ungrouped>',
                'count': len(ungrouped),
                'samples': ungrouped[:self.max_samples],
                'note': 'truncated'
            })

        return patterns

    def _select_examples(
        self,
        instances: List[Dict],
        all_args: List[List[str]],
        all_input_files: List[List[str]],
        all_output_files: List[List[str]]
    ) -> List[Dict[str, Any]]:
        """Select diverse examples maximizing token coverage."""
        if len(instances) <= self.max_examples:
            return [
                self._instance_to_example(instances[i], all_args[i], all_input_files[i], all_output_files[i])
                for i in range(len(instances))
            ]

        selected_indices = []
        covered_tokens = set()
        remaining = list(range(len(instances)))

        while len(selected_indices) < self.max_examples and remaining:
            best_idx = None
            best_new_count = -1

            for idx in remaining:
                tokens = set(all_args[idx])
                new_tokens = tokens - covered_tokens
                if len(new_tokens) > best_new_count:
                    best_new_count = len(new_tokens)
                    best_idx = idx

            if best_idx is not None:
                selected_indices.append(best_idx)
                covered_tokens.update(all_args[best_idx])
                remaining.remove(best_idx)

        return [
            self._instance_to_example(instances[i], all_args[i], all_input_files[i], all_output_files[i])
            for i in selected_indices
        ]

    def _instance_to_example(
        self,
        instance: Dict,
        args: List[str],
        input_files: List[str],
        output_files: List[str]
    ) -> Dict[str, Any]:
        """Convert a process instance to a raw example."""
        executor = instance.get('config', {}).get('executor', {})
        return {
            'args': args,
            'input_files': input_files,
            'output_files': output_files,
            'stdout': executor.get('stdout'),
            'stderr': executor.get('stderr')
        }


def format_signature_for_llm(sig: TaskSignature) -> str:
    """Format a single task signature for LLM consumption."""
    lines = []

    lines.append("=" * 70)
    lines.append(f"TASK TYPE: {sig.task_type}")
    lines.append(f"EXECUTABLE: {sig.executable}")
    lines.append(f"INSTANCES: {sig.instance_count}")
    lines.append("")

    # Input files
    if sig.input_files and sig.input_files.total_count > 0:
        inp = sig.input_files
        if inp.unique_count == 1:
            lines.append(f"INPUT FILES: 1 file (same for all instances)")
            if inp.samples:
                lines.append(f"  {inp.samples[0]}")
        else:
            lines.append(f"INPUT FILES: {inp.unique_count} unique across all instances")
            if inp.suffix_groups:
                suffix_summary = ', '.join(f"{ext} ({cnt})" for ext, cnt in list(inp.suffix_groups.items())[:5])
                lines.append(f"  by extension: {suffix_summary}")
            lines.append(f"  samples: {inp.samples[:4]}")
    else:
        lines.append("INPUT FILES: none")
    lines.append("")

    # Output files
    if sig.output_files and sig.output_files.total_count > 0:
        out = sig.output_files
        if out.unique_count == 1:
            lines.append(f"OUTPUT FILES: 1 file (same for all instances)")
            if out.samples:
                lines.append(f"  {out.samples[0]}")
        else:
            lines.append(f"OUTPUT FILES: {out.unique_count} unique across all instances")
            if out.suffix_groups:
                suffix_summary = ', '.join(f"{ext} ({cnt})" for ext, cnt in list(out.suffix_groups.items())[:5])
                lines.append(f"  by extension: {suffix_summary}")
            lines.append(f"  samples: {out.samples[:4]}")
    else:
        lines.append("OUTPUT FILES: none")
    lines.append("")

    # Arg count stats
    if sig.arg_count_min == sig.arg_count_max:
        lines.append(f"ARGUMENT COUNT: always {sig.arg_count_min}")
    else:
        lines.append(f"ARGUMENT COUNT: {sig.arg_count_min}-{sig.arg_count_max} (typically {sig.arg_count_mode})")
    lines.append("")

    # Token frequency
    lines.append(f"TOKENS IN ALL {sig.instance_count} INSTANCES (in order):")
    if sig.universal_tokens:
        if len(sig.universal_tokens) <= 15:
            for token in sig.universal_tokens:
                lines.append(f"  {token}")
        else:
            for token in sig.universal_tokens[:10]:
                lines.append(f"  {token}")
            lines.append(f"  ... and {len(sig.universal_tokens) - 10} more")
    else:
        lines.append("  (none)")
    lines.append("")

    if sig.common_tokens:
        lines.append("TOKENS IN MOST (>50%) INSTANCES:")
        for token, count in sig.common_tokens[:8]:
            lines.append(f"  {count}/{sig.instance_count}: {token}")
        if len(sig.common_tokens) > 8:
            lines.append(f"  ... and {len(sig.common_tokens) - 8} more")
        lines.append("")

    if sig.variable_token_patterns:
        lines.append("VARIABLE TOKEN PATTERNS:")
        for pat in sig.variable_token_patterns[:6]:
            samples_str = ', '.join(pat['samples'][:3])
            lines.append(f"  {pat['pattern']}: {pat['count']} unique")
            lines.append(f"    e.g.: [{samples_str}]")
        if len(sig.variable_token_patterns) > 6:
            lines.append(f"  ... and {len(sig.variable_token_patterns) - 6} more patterns")
        lines.append("")

    # Stdout
    if sig.has_stdout:
        lines.append(f"STDOUT: {sig.stdout_examples[:2]}")
        lines.append("")

    # Raw examples
    lines.append(f"EXAMPLES ({len(sig.raw_examples)} of {sig.instance_count}):")
    for i, ex in enumerate(sig.raw_examples, 1):
        lines.append(f"\n  #{i}:")
        lines.append(f"    args: {json.dumps(ex['args'])}")

        inputs = ex['input_files']
        outputs = ex['output_files']

        if len(inputs) <= 6:
            lines.append(f"    inputs: {inputs}")
        else:
            lines.append(f"    inputs ({len(inputs)} files): {inputs[:4]} ... +{len(inputs)-4} more")

        if len(outputs) <= 6:
            lines.append(f"    outputs: {outputs}")
        else:
            lines.append(f"    outputs ({len(outputs)} files): {outputs[:4]} ... +{len(outputs)-4} more")

        if ex.get('stdout'):
            lines.append(f"    stdout: {ex['stdout']}")

    lines.append("")
    lines.append("=" * 70)

    return '\n'.join(lines)


def format_all_signatures_for_llm(signatures: List[TaskSignature]) -> str:
    """
    Format all task signatures as structured data for LLM consumption.

    Note: This function only formats the data. LLM instructions are in
    WORKFLOW_DESCRIPTION_PROMPT in prompts.py.
    """
    return '\n'.join(format_signature_for_llm(sig) for sig in signatures)


# Convenience function for integration
def extract_task_signatures(workflow_path: Path, max_examples: int = 3) -> Tuple[List[TaskSignature], str]:
    """
    Extract task signatures and format for LLM.

    Returns:
        Tuple of (signatures list, formatted LLM prompt string)
    """
    extractor = WorkflowExtractor(max_examples=max_examples)

    with open(workflow_path) as f:
        workflow = json.load(f)

    signatures = extractor.extract(workflow)
    formatted = format_all_signatures_for_llm(signatures)

    return signatures, formatted


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(
        description='Extract task signatures from workflow graphs for LLM analysis'
    )
    parser.add_argument('workflow', type=Path, help='Input workflow JSON file')
    parser.add_argument('--prompts', type=Path, default=None,
                        help='Output text file with LLM-ready prompts')
    parser.add_argument('--json', type=Path, default=None,
                        help='Optional: Output JSON file with structured signatures')
    parser.add_argument('--max-examples', type=int, default=3,
                        help='Maximum representative examples per task type (default: 3)')

    args = parser.parse_args()

    # Extract signatures
    signatures, formatted = extract_task_signatures(args.workflow, args.max_examples)

    # Print to stdout if no output file specified
    if args.prompts:
        with open(args.prompts, 'w') as f:
            f.write(formatted)
    else:
        print(formatted)

    # Save JSON if requested
    if args.json:
        def serialize(obj):
            if isinstance(obj, FilePattern):
                return asdict(obj)
            if isinstance(obj, set):
                return list(obj)
            return obj

        with open(args.json, 'w') as f:
            json.dump({
                'workflow': args.workflow.stem,
                'task_types': len(signatures),
                'total_instances': sum(s.instance_count for s in signatures),
                'signatures': [asdict(s) for s in signatures]
            }, f, indent=2, default=serialize)

    # Print summary
    print(f"\nWorkflow: {args.workflow.stem}", file=__import__('sys').stderr)
    print(f"Extracted {len(signatures)} task types from {sum(s.instance_count for s in signatures)} instances", file=__import__('sys').stderr)
    for sig in signatures:
        print(f"  {sig.task_type}: {sig.instance_count} instances, {sig.executable}", file=__import__('sys').stderr)
