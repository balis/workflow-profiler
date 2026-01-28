# Workflow Task Signature Extraction for LLM Analysis

## Implementation Plan

**Version:** 1.0  
**Date:** January 2025  
**Author:** Scientific Workflow Analysis Team

---

## 1. Problem Statement

### Context

Scientific workflows on HPC and Kubernetes clusters consist of many tasks, where each task invokes a command-line tool with specific arguments. These workflows are represented as directed acyclic graphs (DAGs) in JSON format, containing:

- **Processes**: Task instances with executable, arguments, and dataflow connections
- **Signals**: Input/output files connecting tasks

A typical workflow may contain hundreds or thousands of task instances, but only a handful of unique **task types** (e.g., `alignment_to_reference`, `haplotype_caller`, `mProject`).

### The Challenge

We want to use an LLM agent to extract semantic information about each task type:

- What does the task do?
- What software/function is invoked?
- What are the inputs and outputs?
- Which parameters affect resource usage (memory, CPU, I/O)?
- Which parameters affect algorithm behavior?

**The problem**: How do we efficiently pass representative task information to an LLM when:

1. A workflow may have **thousands of task instances**
2. Many instances of the same task type differ only in filenames or sample IDs
3. Different tasks may invoke the **same executable but different functions** (e.g., `picard-wrapper` with `MarkDuplicates.jar` vs. `SortSam.jar`)
4. Command-line argument structure varies across tools (positional args, flags, key=value pairs)
5. We **cannot hardcode** domain knowledge about every possible tool

### Examples of the Complexity

**Same executable, different functions:**
```bash
# Task type: dedup
picard-wrapper MarkDuplicates.jar I=input.bam O=output.bam ...

# Task type: sort_sam  
picard-wrapper SortSam.jar I=input.sam O=output.bam ...
```

**Same tool, different subcommands:**
```bash
# Task type: haplotype_caller
gatk-wrapper -T HaplotypeCaller -I input.bam -o output.vcf ...

# Task type: indel_realign
gatk-wrapper -T IndelRealigner -I input.bam -o output.bam ...
```

**Argument parsing ambiguity:**
```bash
bwa mem -t 4 reference.fa reads.fq
# Is "-t 4" a flag-value pair or two separate arguments?
# We cannot know without tool-specific knowledge.
```

---

## 2. Solution: Token Frequency Analysis with Raw Examples

### Core Insight

Instead of trying to parse or interpret commands (which requires tool-specific knowledge), we use **pure token frequency analysis**:

- Tokens that appear in **100% of instances** → likely structural (flags, subcommands, fixed parameters)
- Tokens that appear in **few instances** → likely instance-specific (filenames, sample IDs)

This is **domain-agnostic** — no hardcoded rules for specific tools. The LLM, with its broad training knowledge, performs the semantic interpretation.

### What We Extract

For each unique task type, we produce:

1. **Basic metadata**: task type name, executable, instance count
2. **Argument statistics**: min/max/typical argument count
3. **Token frequency analysis**:
   - Universal tokens (appear in all instances)
   - Common tokens (appear in >50% of instances)
   - Variable token patterns (grouped by prefix/suffix)
4. **Input/output files**: Extracted from the workflow graph's `signals[]` array
5. **Representative examples**: 2-3 diverse raw command examples

### Design Principles

| Principle | Rationale |
|-----------|-----------|
| **No semantic interpretation** | Tool knowledge belongs in the LLM, not in our extractor |
| **Preserve raw arguments** | Don't try to parse `-t 4` as flag+value; show `["-t", "4"]` |
| **Show variance, not instances** | "100 unique .vcf files" is more useful than listing all 100 |
| **Maximize diversity in examples** | Select examples that cover different argument patterns |
| **Extract actual file names** | Use `signals[]` array to get real input/output files |

---

## 3. Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              PROCESSING PIPELINE                             │
└─────────────────────────────────────────────────────────────────────────────┘

  workflow.json                                                    
       │                                                           
       ▼                                                           
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│  1. PARSE &     │     │  2. TOKEN       │     │  3. FILE        │
│     GROUP       │────▶│     FREQUENCY   │────▶│     PATTERNS    │
│                 │     │     ANALYSIS    │     │                 │
│ Group processes │     │ Count tokens    │     │ Extract I/O     │
│ by task_type    │     │ across all      │     │ from signals[]  │
│                 │     │ instances       │     │                 │
└─────────────────┘     └─────────────────┘     └─────────────────┘
                                                       │           
       ┌───────────────────────────────────────────────┘           
       │                                                           
       ▼                                                           
┌─────────────────┐     ┌─────────────────┐                        
│  4. EXAMPLE     │     │  5. FORMAT      │                        
│     SELECTION   │────▶│     OUTPUT      │                        
│                 │     │                 │                        
│ Pick diverse    │     │ Generate LLM-   │                        
│ representative  │     │ ready prompt    │                        
│ examples        │     │                 │                        
└─────────────────┘     └─────────────────┘                        
                               │                                   
                               ▼                                   
                        prompts.txt                                
                        (optional: signatures.json)                
```

---

## 4. Output Format

### LLM Prompt Structure

```
======================================================================
TASK TYPE: haplotype_caller
EXECUTABLE: gatk-wrapper
INSTANCES: 100

INPUT FILES: 20 unique across all instances
  by extension: .bam (100), .dict (100), .fai (100), ...
  samples: ['sample1.bam', 'sample2.bam', ...]

OUTPUT FILES: 200 unique across all instances
  by extension: .vcf (100), .idx (100)
  samples: ['sample1_Chr01.vcf', 'sample1_Chr01.vcf.idx', ...]

ARGUMENT COUNT: always 16

TOKENS IN ALL 100 INSTANCES (in order):
  -T
  HaplotypeCaller
  --emitRefConfidence
  GVCF
  --variant_index_parameter
  128000
  -R
  Gmax_275_v2.0.fa
  ...

VARIABLE TOKEN PATTERNS:
  *.vcf: 100 unique
    e.g.: [sample1_Chr01.vcf, sample1_Chr02.vcf, ...]
  *.bam: 5 unique
    e.g.: [sample1.bam, sample2.bam, ...]
  <ungrouped>: 20 unique
    e.g.: [Chr01, Chr02, Chr03, ...]

EXAMPLES (3 of 100):

  #1:
    args: ["-T", "HaplotypeCaller", "--emitRefConfidence", "GVCF", ...]
    inputs (12 files): ['reference.dict', 'sample1.bam', ...] ... +8 more
    outputs: ['sample1_Chr01.vcf', 'sample1_Chr01.vcf.idx']

  #2:
    args: ["-T", "HaplotypeCaller", "--emitRefConfidence", "GVCF", ...]
    inputs (12 files): ['reference.dict', 'sample2.bam', ...] ... +8 more
    outputs: ['sample2_Chr02.vcf', 'sample2_Chr02.vcf.idx']
======================================================================
```

### What the LLM Can Derive

From this output, an LLM with knowledge of GATK immediately recognizes:

- **Tool**: GATK (Genome Analysis Toolkit)
- **Function**: HaplotypeCaller (variant calling)
- **Purpose**: Call germline SNPs and indels via local re-assembly
- **Inputs**: BAM files (aligned reads), reference genome files
- **Outputs**: VCF files (variant calls) with index files
- **Resource parameters**: `--variant_index_parameter 128000` affects memory
- **Parallelization**: Task is parallelized by chromosome (`-L Chr01`, etc.)

---

## 5. Implementation

### Usage

```bash
# Basic usage - generate LLM prompt
python workflow_extractor.py workflow.json --prompts prompts.txt

# With optional JSON output
python workflow_extractor.py workflow.json --prompts prompts.txt --json signatures.json

# Customize example count
python workflow_extractor.py workflow.json --prompts prompts.txt --max-examples 5
```

### Code

```python
#!/usr/bin/env python3
"""
Workflow Task Signature Extractor

Extracts compact, LLM-ready task signatures from scientific workflow graphs.
Uses pure token frequency analysis - no domain-specific interpretation.

Usage:
    python workflow_extractor.py workflow.json --prompts prompts.txt [--json signatures.json]
"""

import json
import argparse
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
            all_args.append(exec_cfg.get('args', []))
            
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
            arg_count_min=min(arg_counts),
            arg_count_max=max(arg_counts),
            arg_count_mode=arg_count_counter.most_common(1)[0][0],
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
            
            if '=' in token:
                key = token.split('=', 1)[0]
                by_prefix[f"{key}=*"].append(token)
                grouped = True
            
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
                self._instance_to_example(instances[i], all_input_files[i], all_output_files[i])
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
            self._instance_to_example(instances[i], all_input_files[i], all_output_files[i])
            for i in selected_indices
        ]
    
    def _instance_to_example(
        self, 
        instance: Dict, 
        input_files: List[str], 
        output_files: List[str]
    ) -> Dict[str, Any]:
        """Convert a process instance to a raw example."""
        executor = instance.get('config', {}).get('executor', {})
        return {
            'args': executor.get('args', []),
            'input_files': input_files,
            'output_files': output_files,
            'stdout': executor.get('stdout'),
            'stderr': executor.get('stderr')
        }


def format_for_llm(sig: TaskSignature) -> str:
    """Format signature for LLM consumption."""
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
        if len(sig.universal_tokens) <= 10:
            for token in sig.universal_tokens:
                lines.append(f"  {token}")
        else:
            lines.append(f"  {sig.universal_tokens[:10]}")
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


def generate_llm_prompt(signatures: List[TaskSignature], workflow_name: str) -> str:
    """Generate complete LLM prompt."""
    
    total_instances = sum(s.instance_count for s in signatures)
    
    preamble = f"""# Workflow Task Analysis Request

**Workflow:** {workflow_name}
**Task Types:** {len(signatures)}
**Total Task Instances:** {total_instances}

Below are raw signatures for each task type, showing:
- Token frequency analysis (what's constant vs. variable across instances)
- Actual input/output file names (from workflow graph)  
- Raw argument arrays (preserving CLI structure)
- Representative examples

For each task, determine:
1. **Software/Function**: What tool and subcommand/function is invoked?
2. **Purpose**: What does this task accomplish?
3. **Inputs/Outputs**: File types and formats?
4. **Resource Parameters**: Which args affect memory, CPU, I/O?
5. **Algorithm Parameters**: Which args affect computation behavior?

Arguments are raw arrays - e.g., ["-t", "4"] could be flag+value pair.
Use your knowledge of the tools to interpret.

---

"""
    
    body = '\n'.join(format_for_llm(sig) for sig in signatures)
    
    return preamble + body


def main():
    parser = argparse.ArgumentParser(
        description='Extract task signatures from workflow graphs for LLM analysis'
    )
    parser.add_argument('workflow', type=Path, help='Input workflow JSON file')
    parser.add_argument('--prompts', type=Path, required=True,
                        help='Output text file with LLM-ready prompts')
    parser.add_argument('--json', type=Path, default=None,
                        help='Optional: Output JSON file with structured signatures')
    parser.add_argument('--max-examples', type=int, default=3,
                        help='Maximum representative examples per task type (default: 3)')
    
    args = parser.parse_args()
    
    # Load workflow
    with open(args.workflow) as f:
        workflow = json.load(f)
    
    workflow_name = workflow.get('name', args.workflow.stem)
    
    # Extract signatures
    extractor = WorkflowExtractor(max_examples=args.max_examples)
    signatures = extractor.extract(workflow)
    
    # Save prompts (primary output)
    with open(args.prompts, 'w') as f:
        f.write(generate_llm_prompt(signatures, workflow_name))
    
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
                'workflow': workflow_name,
                'task_types': len(signatures),
                'total_instances': sum(s.instance_count for s in signatures),
                'signatures': [asdict(s) for s in signatures]
            }, f, indent=2, default=serialize)
    
    # Print summary
    print(f"Workflow: {workflow_name}")
    print(f"Extracted {len(signatures)} task types from {sum(s.instance_count for s in signatures)} instances")
    print(f"Output: {args.prompts}" + (f", {args.json}" if args.json else ""))
    print()
    for sig in signatures:
        print(f"  {sig.task_type}: {sig.instance_count} instances, {sig.executable}")


if __name__ == '__main__':
    main()
```

---

## 6. Performance

### Compression Ratios

| Workflow | Raw JSON | Instances | Task Types | Prompt | Compression |
|----------|----------|-----------|------------|--------|-------------|
| Soykb157 (bioinformatics) | 8,665 lines | 156 | 14 | 580 lines | **15x** |
| Montage (astronomy) | 23,475 lines | 607 | 8 | 367 lines | **64x** |

Compression improves with more instances per task type, as the token frequency analysis effectively deduplicates repetitive information.

### Token Estimates

For a typical workflow:
- ~30-50 lines per task type
- ~2,000-4,000 tokens total for 8-15 task types
- Fits comfortably in a single LLM context window

---

## 7. Integration with LLM Agent

### Simple Approach: Single Prompt

```python
import anthropic

# Load extracted prompt
with open('prompts.txt') as f:
    task_signatures = f.read()

client = anthropic.Anthropic()
response = client.messages.create(
    model="claude-sonnet-4-20250514",
    max_tokens=4096,
    messages=[{
        "role": "user",
        "content": task_signatures
    }]
)
```

### Advanced Approach: Per-Task Analysis with Web Search

```python
# Parse prompt to get task types, then analyze each with web search
for task_block in parse_task_blocks(prompts_text):
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        tools=[web_search_tool],
        messages=[{
            "role": "user", 
            "content": f"""Analyze this task and search for documentation:

{task_block}

Search for the tool's official documentation to determine:
1. Exact memory requirements based on parameters
2. CPU scaling behavior
3. I/O patterns
"""
        }]
    )
```

---

## 8. Limitations and Future Work

### Current Limitations

1. **No cross-task analysis**: Each task type is analyzed independently; we don't capture patterns across related tasks
2. **Greedy example selection**: The diversity-maximizing algorithm is greedy, not optimal
3. **Static extraction**: Signatures are computed once, not updated as workflows evolve

### Potential Enhancements

1. **Workflow DAG summary**: Add which task types feed into which
2. **Input/output cardinality**: "1 input → 2 outputs per instance" vs. "N inputs → 1 output"
3. **Repeated flag detection**: Note when flags like `--variant` appear multiple times
4. **Cross-workflow aggregation**: Build a database of task signatures across many workflows

---

## 9. Conclusion

This implementation provides a practical, domain-agnostic solution for extracting task information from scientific workflows. By using token frequency analysis instead of tool-specific parsing, we achieve:

- **Broad applicability**: Works with any command-line tool
- **High compression**: 15-64x reduction in data size
- **LLM-friendly output**: Natural text format that LLMs can interpret
- **Preserved fidelity**: Raw examples allow the LLM to verify its interpretations

The extracted signatures provide a solid foundation for LLM-based workflow analysis, resource estimation, and documentation generation.
