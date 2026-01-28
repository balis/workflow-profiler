# Workflow Profiler Agent

An AI-powered agent that analyzes HyperFlow workflow DAGs and recommends Kubernetes resource allocations using a verified reasoning loop.

## Overview

Workflow Profiler uses LangGraph to orchestrate a multi-stage analysis pipeline that:

1. **Parses** HyperFlow workflow JSON files into directed acyclic graphs
2. **Describes** each task using LLM-powered semantic analysis
3. **Researches** resource requirements from documentation, web, and GitHub
4. **Synthesizes** evidence into task profiles
5. **Verifies** claims through self-critique and plausibility checks
6. **Recommends** Kubernetes resource allocations (CPU/memory requests and limits)

## Pipeline Architecture

```mermaid
flowchart TD
    subgraph Input
        WF[workflow.json]
        MAT[Materials<br/>PDFs, docs]
    end

    subgraph "Verified Reasoning Loop"
        INGEST[INGEST<br/>Parse workflow DAG<br/>Discover materials]
        DESCRIBE[DESCRIBE<br/>LLM analyzes task signatures<br/>Identifies tools & functions]
        ANALYZE[ANALYZE<br/>Match knowledge base<br/>Identify research needs]
        PLAN[PLAN<br/>Create research questions<br/>Prioritize tasks]
        GATHER[GATHER<br/>Search materials<br/>Web search<br/>GitHub research]
        SYNTHESIZE[SYNTHESIZE<br/>Combine evidence<br/>Create task profiles]
        VERIFY[VERIFY<br/>Self-critique<br/>Plausibility checks]
        DECIDE[DECIDE<br/>Generate K8s recommendations<br/>Create final report]
    end

    subgraph Output
        REPORT[workflow_resources.md<br/>Resource recommendations]
        JSON[workflow_resources.json<br/>Structured output]
    end

    WF --> INGEST
    MAT --> INGEST
    INGEST --> DESCRIBE
    DESCRIBE --> ANALYZE
    ANALYZE --> PLAN
    PLAN --> GATHER
    GATHER -->|need more evidence| GATHER
    GATHER -->|sufficient evidence| SYNTHESIZE
    SYNTHESIZE --> VERIFY
    VERIFY --> DECIDE
    DECIDE --> REPORT
    DECIDE --> JSON

    style DESCRIBE fill:#e1f5fe
    style GATHER fill:#fff3e0
    style VERIFY fill:#f3e5f5
```

## Task Signature Extraction

Workflow Profiler uses a domain-agnostic **token frequency analysis** approach to understand workflow tasks:

```mermaid
flowchart LR
    subgraph "Token Frequency Analysis"
        RAW[Raw Arguments<br/>from all instances]
        FREQ[Frequency<br/>Analysis]
        UNI[Universal Tokens<br/>100% of instances]
        COM[Common Tokens<br/>>50% of instances]
        VAR[Variable Tokens<br/>Instance-specific]
    end

    subgraph "LLM Interpretation"
        SIG[Task Signature]
        LLM[LLM with domain<br/>knowledge]
        SEM[Semantic<br/>Understanding]
    end

    RAW --> FREQ
    FREQ --> UNI
    FREQ --> COM
    FREQ --> VAR
    UNI --> SIG
    COM --> SIG
    VAR --> SIG
    SIG --> LLM
    LLM --> SEM
```

**Example**: For a task with executable `gatk-wrapper`:
- **Universal tokens**: `-T`, `HaplotypeCaller`, `--emitRefConfidence`, `GVCF`
- **Common tokens**: `-L` (chromosome), `-R` (reference)
- **Variable tokens**: Input BAM files, output VCF files

The LLM interprets these patterns to identify: **GATK HaplotypeCaller** for variant calling.

## Installation

```bash
# Clone the repository
git clone <repository-url>
cd workflow-profiler-agent

# Install dependencies
pip install -r requirements.txt

# Set up API key
export GOOGLE_API_KEY="your-api-key"
```

## Usage

### Full Agent Run

```bash
python workflow_profiler.py analyze <path-to-workflow.json>
```

This runs the complete pipeline and generates:
- `<workflow>_resources.yaml` - Machine-readable YAML output
- `<workflow>_resources.md` - Human-readable report

### Inspect Workflow

```bash
python workflow_profiler.py inspect <path-to-workflow.json>
```

Shows workflow structure, task types, and available materials without running full analysis.

### List Known Tools

```bash
python workflow_profiler.py list-tools
```

Lists all tools in the knowledge base.

### Test Describe Phase Only

```bash
python tests/test_describe.py <path-to-workflow.json>
```

This tests just the workflow description phase (useful for debugging) and generates:
- `describe_test.json` - Raw LLM response
- `describe_test.md` - Human-readable workflow description

## Project Structure

```
workflow-profiler-agent/
├── workflow_profiler.py       # CLI entry point
├── workflow_profiler/         # Main package
│   ├── __init__.py            # Package exports
│   ├── agent.py               # LangGraph agent definition
│   ├── nodes.py               # Node implementations for each phase
│   ├── prompts.py             # LLM prompts
│   ├── parser.py              # Workflow parsing and metrics
│   ├── workflow_extractor.py  # Token frequency analysis
│   ├── models.py              # Data models (TaskProfile, Recommendation, etc.)
│   ├── tools.py               # Research tools (web search, GitHub, etc.)
│   ├── knowledge_base.py      # Knowledge base interface
│   ├── verification.py        # Plausibility checking
│   ├── config.py              # Configuration
│   ├── tracer.py              # LLM call tracing
│   └── output.py              # YAML/Markdown report generation
├── data/
│   └── knowledge_base.yaml    # Built-in tool profiles
├── tests/
│   └── test_describe.py       # Isolated describe phase testing
└── examples/
    └── soykb-157/             # Example workflow with outputs
```

## Agent State Flow

```mermaid
stateDiagram-v2
    [*] --> INGEST: workflow_path

    INGEST --> DESCRIBE: graph, metadata,<br/>task_types, materials

    DESCRIBE --> ANALYZE: workflow_description,<br/>domain, graph_metrics

    ANALYZE --> PLAN: tool_matches

    PLAN --> GATHER: research_questions,<br/>tasks_needing_research

    GATHER --> GATHER: need more evidence
    GATHER --> SYNTHESIZE: evidence_gathered

    SYNTHESIZE --> VERIFY: task_profiles, claims

    VERIFY --> DECIDE: verified_profiles,<br/>verification_results

    DECIDE --> [*]: recommendations,<br/>final_report
```

## Key Features

### Domain-Agnostic Task Analysis
- No hard-coded tool patterns
- Token frequency analysis extracts what's constant vs. variable
- LLM uses its broad knowledge to interpret semantics

### Multi-Source Research
- **Materials**: PDFs, documentation in workflow directory
- **Web Search**: Official docs, benchmarks, tutorials
- **GitHub**: READMEs, issues discussing performance

### Verified Reasoning
- Self-critique of synthesized claims
- Plausibility checks for resource estimates
- Confidence scores for all recommendations

### Kubernetes-Ready Output
- CPU requests and limits (millicores)
- Memory requests and limits (Mi/Gi)
- Rationale and warnings for each recommendation

## Example Output

For a genomics variant calling workflow (14 task types, 156 total tasks):

| Task | Software | Function | CPU | Memory | I/O |
|------|----------|----------|-----|--------|-----|
| haplotype_caller | GATK | HaplotypeCaller | high | medium | high |
| alignment_to_reference | BWA | mem | high | medium | high |
| sort_sam | Picard | SortSam | medium | medium | high |
| dedup | Picard | MarkDuplicates | medium | medium | high |

**Recommendations**:
```yaml
haplotype_caller:
  cpu_request: "2000m"
  cpu_limit: "4000m"
  memory_request: "4Gi"
  memory_limit: "8Gi"
  confidence: 75%
```

## Configuration

Edit `config.py` to customize:

```python
# LLM settings
DEFAULT_MODEL = "gemini-2.0-flash"

# Research settings
MAX_RESEARCH_ITERATIONS = 3
MIN_CONFIDENCE_THRESHOLD = 0.5
HIGH_CONFIDENCE_THRESHOLD = 0.8

# Default resources (when confidence is low)
DEFAULT_CPU_REQUEST = "500m"
DEFAULT_MEMORY_REQUEST = "1Gi"
```

## Supported Workflow Domains

Workflow Profiler has been tested with:
- **Genomics**: BWA, GATK, Picard, samtools pipelines
- **Astronomy**: Montage workflows
- **General**: Any HyperFlow workflow

The domain-agnostic approach means it can analyze workflows from any scientific domain.

## License

[Add license information]
