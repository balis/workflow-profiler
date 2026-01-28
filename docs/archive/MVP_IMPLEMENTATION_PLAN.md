# MVP Implementation Plan: HyperFlow Workflow Planner Agent

## Overview

An LLM-powered agent built with **LangGraph** that analyzes workflow DAGs before execution to recommend resource provisioning. The agent uses an **evidence-based verified reasoning loop** to avoid hallucinations and ensure all recommendations are grounded in solid sources.

## Core Design Principles

| Principle | Implementation |
|-----------|----------------|
| **No unsourced claims** | Every fact must have provenance (paper, web URL, KB) |
| **Explicit uncertainty** | Confidence scores on everything, propagated through reasoning |
| **Self-verification** | Agent critiques its own conclusions before committing |
| **Graceful degradation** | Better to say "unknown" than hallucinate |

---

## Verified Reasoning Architecture

### The Five-Stage Loop

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    Verified Reasoning Loop                                   │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌──────────┐    ┌──────────┐    ┌───────────┐    ┌──────────┐    ┌───────┐│
│  │  PLAN    │───▶│  GATHER  │───▶│ SYNTHESIZE│───▶│  VERIFY  │───▶│DECIDE ││
│  └──────────┘    └──────────┘    └───────────┘    └──────────┘    └───────┘│
│       │              │                │                │              │     │
│       ▼              ▼                ▼                ▼              ▼     │
│  ┌──────────┐   ┌──────────┐    ┌───────────┐   ┌───────────┐   ┌────────┐│
│  │Research  │   │ Evidence │    │  Claims   │   │ Verified  │   │ Final  ││
│  │Questions │   │   Store  │    │ + Sources │   │  Claims   │   │ Output ││
│  └──────────┘   └──────────┘    └───────────┘   └───────────┘   └────────┘│
│                                                                              │
│  ◄─────────────────── Feedback Loop ──────────────────────────────────────► │
│  (If verification fails, return to GATHER with refined questions)           │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Stage Descriptions

| Stage | Purpose | Output |
|-------|---------|--------|
| **PLAN** | Identify what we need to know for each task | Research questions with required confidence |
| **GATHER** | Collect raw evidence without interpretation | Evidence items with sources and reliability |
| **SYNTHESIZE** | Form claims from evidence with citations | Claims with confidence scores |
| **VERIFY** | Self-critique, plausibility checks, cross-reference | Verified/uncertain/contradicted status |
| **DECIDE** | Apply decision policy based on confidence | Final recommendations or "unknown" |

---

## Data Structures

### Evidence (Raw, Uninterpreted)

```python
@dataclass
class Evidence:
    """A piece of raw evidence from a source."""
    content: str                    # The actual information
    source_type: str                # "peer_reviewed", "official_docs", "web", "kb", "inferred"
    source_ref: str                 # "paper:soykb-paper.pdf:page3", "web:https://..."
    extraction_method: str          # "direct_quote", "summary", "inference"
    raw_context: str                # Surrounding text for verification
    reliability: float              # Based on source type

# Source reliability weights
SOURCE_RELIABILITY = {
    "peer_reviewed": 0.95,
    "official_docs": 0.85,
    "knowledge_base": 0.80,
    "web_authoritative": 0.70,
    "web_general": 0.50,
    "inferred": 0.40,
}
```

### Claim (Synthesized from Evidence)

```python
@dataclass
class Claim:
    """A claim derived from evidence."""
    statement: str                  # "BWA mem uses ~95% CPU when running"
    evidence: list[Evidence]        # Supporting evidence
    reasoning: str                  # How we derived this
    confidence: float               # Computed from evidence
    verification_status: str        # "verified", "uncertain", "contradicted"
    contradictions: list[Evidence]  # Evidence that disagrees
```

### Research Question

```python
@dataclass
class ResearchQuestion:
    """A question the agent needs to answer."""
    question: str                   # "What is BWA's typical CPU utilization?"
    information_type: str           # "cpu_usage", "memory_usage", "io_pattern"
    required_confidence: float      # Minimum confidence to accept
    fallback_strategy: str          # What to do if can't find answer
```

### Task Profile

```python
@dataclass
class TaskProfile:
    """Resource profile for a workflow task."""
    task_type: str
    category: str                   # "CPU_bound", "IO_bound", "memory_bound", "balanced", "unknown"

    # Resource characteristics (all optional, with confidence)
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
```

### Working Memory

```python
@dataclass
class WorkingMemory:
    """
    Explicit separation of facts vs hypotheses.
    Prevents hallucinated "facts" from polluting reasoning.
    """
    # Verified facts (high confidence)
    facts: dict[str, Claim]

    # Hypotheses under investigation
    hypotheses: dict[str, Claim]

    # Raw evidence store
    evidence: list[Evidence]

    # Research state
    questions_pending: list[ResearchQuestion]
    questions_answered: list[ResearchQuestion]

    # Audit trail
    reasoning_trace: list[dict]
```

---

## Knowledge Base (MVP: Simple Document)

For MVP, the knowledge base is a single YAML file that accumulates findings:

### `knowledge_base.yaml`

```yaml
version: "1.0"
last_updated: "2026-01-28T12:00:00Z"

# Pre-seeded knowledge about common tools
tools:
  bwa:
    aliases: ["bwa-mem", "bwa-wrapper", "bwa-mem2"]
    category: "CPU_bound"
    domain: "genomics"
    description: "Burrows-Wheeler Aligner for short read alignment"
    cpu_util: 0.95
    memory_mb: 8000
    confidence: 0.90
    sources:
      - "Li H, Durbin R. Fast and accurate short read alignment (2009)"
      - "https://github.com/lh3/bwa"

  gatk_haplotypecaller:
    aliases: ["gatk-wrapper", "HaplotypeCaller", "haplotype_caller"]
    category: "CPU_bound"
    domain: "genomics"
    description: "GATK variant caller using HaplotypeCaller algorithm"
    cpu_util: 0.85
    memory_mb: 4000
    confidence: 0.85
    sources:
      - "McKenna et al. The Genome Analysis Toolkit (2010)"

  picard:
    aliases: ["picard-wrapper", "SortSam", "MarkDuplicates"]
    category: "IO_bound"
    domain: "genomics"
    description: "Picard tools for BAM/SAM manipulation"
    cpu_util: 0.30
    memory_mb: 8000
    confidence: 0.80
    sources:
      - "https://broadinstitute.github.io/picard/"

  mProject:
    aliases: ["mProjectPP"]
    category: "CPU_bound"
    domain: "astronomy"
    description: "Montage image reprojection tool"
    cpu_util: 0.87
    memory_mb: 50
    duration_s: 1.7
    confidence: 0.85
    sources:
      - "Berriman et al. Montage: a grid-enabled image mosaic service"

  mDiffFit:
    category: "balanced"
    domain: "astronomy"
    description: "Montage difference fitting between images"
    cpu_util: 0.28
    memory_mb: 20
    duration_s: 0.6
    confidence: 0.85
    sources:
      - "Juve et al. Characterizing and Profiling Scientific Workflows (2013)"

  mAdd:
    category: "IO_bound"
    domain: "astronomy"
    description: "Montage image co-addition"
    cpu_util: 0.08
    memory_mb: 50
    io_pattern: "read_heavy"
    confidence: 0.85
    sources:
      - "Juve et al. Characterizing and Profiling Scientific Workflows (2013)"

# Learned profiles from analysis (appended by agent)
learned:
  # Agent adds new findings here with full provenance
```

---

## LangGraph Agent Design

### State Schema

```python
class AgentState(TypedDict):
    # === Inputs ===
    workflow_path: str
    workflow_name: str

    # === Parsed Data ===
    workflow_graph: Optional[nx.DiGraph]
    task_types: list[str]
    graph_metrics: Optional[dict]

    # === Discovered Materials ===
    materials: list[dict]  # {"type": "pdf", "path": "...", "content": "..."}

    # === Working Memory ===
    working_memory: WorkingMemory

    # === Research State ===
    current_task: Optional[str]  # Task being researched
    research_plan: list[ResearchQuestion]

    # === Output ===
    task_profiles: dict[str, TaskProfile]
    recommendations: list[dict]

    # === Control ===
    iteration_count: int
    max_iterations: int
```

### Agent Graph

```
                         ┌─────────────┐
                         │    START    │
                         └──────┬──────┘
                                │
                                ▼
                         ┌─────────────┐
                         │   ingest    │  Load workflow + auto-discover materials
                         └──────┬──────┘
                                │
                                ▼
                         ┌─────────────┐
                         │   analyze   │  Parse DAG, compute metrics
                         └──────┬──────┘
                                │
                                ▼
                         ┌─────────────┐
                         │    plan     │  Create research questions per task
                         └──────┬──────┘
                                │
                ┌───────────────┴───────────────┐
                │      For each unknown task    │
                │               │               │
                │               ▼               │
                │        ┌─────────────┐        │
                │   ┌───▶│   gather    │◀───┐   │  Collect evidence
                │   │    └──────┬──────┘    │   │
                │   │           │           │   │
                │   │           ▼           │   │
                │   │    ┌─────────────┐    │   │
                │   │    │ synthesize  │    │   │  Form claims
                │   │    └──────┬──────┘    │   │
                │   │           │           │   │
                │   │           ▼           │   │
                │   │    ┌─────────────┐    │   │
                │   │    │   verify    │────┘   │  Self-critique
                │   │    └──────┬──────┘        │
                │   │           │               │
                │   │    (confidence < threshold │
                │   │     AND iterations < max?) │
                │   │           │               │
                │   └───────────┘               │
                │               │               │
                └───────────────┴───────────────┘
                                │
                                ▼
                         ┌─────────────┐
                         │   decide    │  Apply decision policy
                         └──────┬──────┘
                                │
                                ▼
                         ┌─────────────┐
                         │   output    │  Generate recommendations + update KB
                         └──────┬──────┘
                                │
                                ▼
                         ┌─────────────┐
                         │    END      │
                         └─────────────┘
```

---

## Node Implementations

### 1. `ingest` - Load Materials

```python
async def ingest(state: AgentState) -> AgentState:
    """
    Load workflow and auto-discover all materials in directory.
    """
    workflow_dir = Path(state["workflow_path"])
    materials = []

    # Required: workflow.json
    workflow_json = workflow_dir / "workflow.json"
    if not workflow_json.exists():
        raise FileNotFoundError("workflow.json not found")

    # Auto-discover materials
    for pattern, material_type in [
        ("*.pdf", "paper"),
        ("*.txt", "documentation"),
        ("*.md", "documentation"),
        ("WORKFLOW-INFO.txt", "metadata"),
    ]:
        for path in workflow_dir.glob(pattern):
            content = extract_content(path, material_type)
            materials.append({
                "type": material_type,
                "path": str(path),
                "content": content
            })

    return {**state, "materials": materials}
```

### 2. `plan` - Create Research Plan

```python
PLAN_PROMPT = """
You are planning research to understand resource requirements for workflow tasks.

## Workflow: {workflow_name}
## Task Types Found: {task_types}
## Known from Knowledge Base: {known_tasks}
## Unknown Tasks: {unknown_tasks}

## Available Materials:
{materials_summary}

For each UNKNOWN task, create research questions. Focus on:
1. CPU utilization (is it CPU-bound, IO-bound?)
2. Memory requirements
3. I/O patterns (read-heavy, write-heavy?)
4. Typical duration

Output a research plan as JSON:
```json
{{
  "task_name": {{
    "questions": [
      {{
        "question": "What is the CPU utilization of X?",
        "information_type": "cpu_usage",
        "required_confidence": 0.7,
        "search_strategy": "Check paper first, then web search"
      }}
    ]
  }}
}}
```

Be specific. If you already know something from the materials, note it.
"""

async def plan(state: AgentState) -> AgentState:
    """Create research plan for unknown tasks."""
    # Check KB for known tasks
    known_tasks = []
    unknown_tasks = []

    for task_type in state["task_types"]:
        if kb.lookup(task_type):
            known_tasks.append(task_type)
        else:
            unknown_tasks.append(task_type)

    # Generate research plan via LLM
    response = await llm.ainvoke(PLAN_PROMPT.format(...))
    research_plan = parse_research_plan(response)

    return {**state, "research_plan": research_plan, "unknown_tasks": unknown_tasks}
```

### 3. `gather` - Collect Evidence

```python
GATHER_PROMPT = """
You are gathering evidence about: {task_name}
Research question: {question}

## Available Sources:
1. Materials provided:
{materials_content}

2. Knowledge base (pre-existing knowledge):
{kb_content}

3. You may request a web search if needed.

## Instructions:
- Extract ONLY factual information with clear sources
- Do NOT interpret or conclude yet - just gather raw evidence
- Quote directly when possible
- Note the source precisely (e.g., "paper:soykb-paper.pdf:page 3")

Output evidence as JSON:
```json
{{
  "evidence": [
    {{
      "content": "The exact quote or fact",
      "source_type": "peer_reviewed|official_docs|web|inferred",
      "source_ref": "paper:filename.pdf:page X",
      "raw_context": "Surrounding paragraph for context",
      "reliability": 0.95
    }}
  ],
  "needs_web_search": true/false,
  "web_search_query": "query if needed"
}}
```
"""

async def gather(state: AgentState) -> AgentState:
    """Collect evidence for current research question."""
    task = state["current_task"]
    question = state["current_question"]

    # First pass: check materials and KB
    response = await llm.ainvoke(GATHER_PROMPT.format(...))
    evidence = parse_evidence(response)

    # Web search if needed
    if response.needs_web_search:
        web_results = await web_search(response.web_search_query)
        web_evidence = extract_evidence_from_web(web_results)
        evidence.extend(web_evidence)

    # Store in working memory
    state["working_memory"].evidence.extend(evidence)

    return state
```

### 4. `synthesize` - Form Claims

```python
SYNTHESIZE_PROMPT = """
You are synthesizing evidence into claims about: {task_name}

## Collected Evidence:
{evidence_formatted}

## Instructions:
- Form clear claims based ONLY on the evidence provided
- Each claim must cite specific evidence
- Calculate confidence based on:
  - Source reliability (peer_reviewed=0.95, web=0.50, etc.)
  - Number of agreeing sources (more = higher confidence)
  - Specificity of evidence (direct statement > inference)
- If evidence is contradictory, note the contradiction
- Do NOT make claims beyond what evidence supports

Output claims as JSON:
```json
{{
  "claims": [
    {{
      "statement": "BWA uses approximately 95% CPU utilization",
      "evidence_indices": [0, 2],
      "reasoning": "Evidence 0 directly states this, Evidence 2 confirms",
      "confidence": 0.87,
      "contradictions": []
    }}
  ]
}}
```

Be conservative. It's better to have fewer high-confidence claims than many uncertain ones.
"""

async def synthesize(state: AgentState) -> AgentState:
    """Form claims from gathered evidence."""
    evidence = state["working_memory"].evidence

    response = await llm.ainvoke(SYNTHESIZE_PROMPT.format(
        evidence_formatted=format_evidence(evidence)
    ))

    claims = parse_claims(response)

    # Compute confidence scores
    for claim in claims:
        claim.confidence = compute_confidence(claim, evidence)

    state["working_memory"].hypotheses.update({
        c.statement: c for c in claims
    })

    return state
```

### 5. `verify` - Self-Critique and Validation

```python
VERIFY_PROMPT = """
You are critically evaluating claims about: {task_name}

## Claims to Verify:
{claims_formatted}

## Original Evidence:
{evidence_formatted}

## Verification Tasks:
1. **Self-Critique**: What assumptions are being made? What could be wrong?
2. **Plausibility Check**: Do the numbers make sense?
   - CPU utilization should be 0.0-1.0
   - Memory should be reasonable (1MB - 100GB for most tasks)
   - If "CPU-bound", CPU util should be >0.5
   - If "IO-bound", CPU util should be <0.5
3. **Source Check**: Is the evidence actually supporting the claim?
4. **Confidence Adjustment**: Should confidence be raised or lowered?

Output verification results as JSON:
```json
{{
  "verifications": [
    {{
      "claim": "BWA uses ~95% CPU",
      "issues_found": ["None - claim is well-supported"],
      "plausibility": "PASS",
      "confidence_adjustment": 0,
      "final_confidence": 0.87,
      "status": "verified"
    }}
  ],
  "needs_more_research": false,
  "additional_questions": []
}}
```

Be skeptical. Flag anything uncertain.
"""

async def verify(state: AgentState) -> AgentState:
    """Verify claims through self-critique and plausibility checks."""
    claims = list(state["working_memory"].hypotheses.values())

    response = await llm.ainvoke(VERIFY_PROMPT.format(...))
    verifications = parse_verifications(response)

    # Apply plausibility checker
    for v in verifications:
        issues = plausibility_check(v.claim)
        if issues:
            v.status = "uncertain"
            v.confidence_adjustment = -0.2
            v.issues_found.extend(issues)

    # Update claims with verification status
    for v in verifications:
        claim = state["working_memory"].hypotheses.get(v.claim)
        if claim:
            claim.verification_status = v.status
            claim.confidence += v.confidence_adjustment

    # Check if we need more research
    if response.needs_more_research and state["iteration_count"] < state["max_iterations"]:
        state["research_plan"].extend(response.additional_questions)
        return {**state, "needs_more_gathering": True}

    return {**state, "needs_more_gathering": False}
```

### 6. `decide` - Apply Decision Policy

```python
async def decide(state: AgentState) -> AgentState:
    """Apply decision policy to form final task profiles."""
    profiles = {}

    for task_type in state["task_types"]:
        # Check KB first
        kb_profile = kb.lookup(task_type)
        if kb_profile and kb_profile.confidence >= 0.8:
            profiles[task_type] = kb_profile
            profiles[task_type].sources.append("knowledge_base")
            continue

        # Use verified claims
        claims = get_claims_for_task(state["working_memory"], task_type)

        profile = TaskProfile(task_type=task_type)

        for claim in claims:
            if claim.verification_status == "verified" and claim.confidence >= 0.7:
                apply_claim_to_profile(profile, claim)
            elif claim.verification_status == "verified" and claim.confidence >= 0.5:
                apply_claim_to_profile(profile, claim, with_warning=True)
            else:
                # Low confidence - use conservative default
                profile.overall_confidence = min(profile.overall_confidence, 0.3)

        # Fill gaps with conservative defaults
        if profile.category == "unknown":
            profile.category = "balanced"
            profile.overall_confidence = 0.3

        profiles[task_type] = profile

    return {**state, "task_profiles": profiles}
```

---

## Plausibility Checker

```python
class PlausibilityChecker:
    """Domain-specific sanity checks."""

    def check(self, claim: Claim) -> list[str]:
        issues = []

        # Extract numbers from claim
        numbers = extract_numbers(claim.statement)

        # CPU utilization checks
        if "cpu" in claim.statement.lower():
            for n in numbers:
                if n > 1.0:
                    issues.append(f"CPU utilization {n} > 1.0 (should be 0-1)")
                if n < 0:
                    issues.append(f"CPU utilization {n} < 0 (invalid)")

        # Memory checks
        if "memory" in claim.statement.lower() or "ram" in claim.statement.lower():
            for n in numbers:
                if n > 1_000_000:  # > 1TB
                    issues.append(f"Memory {n}MB seems too high")
                if n < 1:
                    issues.append(f"Memory {n}MB seems too low")

        # Category consistency
        if "cpu-bound" in claim.statement.lower() or "cpu_bound" in claim.statement.lower():
            cpu_util = extract_cpu_util(claim)
            if cpu_util and cpu_util < 0.5:
                issues.append(f"Claimed CPU-bound but utilization is {cpu_util}")

        if "io-bound" in claim.statement.lower() or "io_bound" in claim.statement.lower():
            cpu_util = extract_cpu_util(claim)
            if cpu_util and cpu_util > 0.7:
                issues.append(f"Claimed IO-bound but CPU utilization is {cpu_util}")

        return issues
```

---

## File Structure

```
wfplanner-agent/
├── wfplanner.py           # CLI entry point
├── agent.py               # LangGraph agent definition
├── nodes.py               # Node implementations (ingest, plan, gather, etc.)
├── tools.py               # Agent tools (web search, PDF extraction)
├── parser.py              # HyperFlow workflow parser
├── analyzer.py            # DAG structural analysis
├── models.py              # Data classes (Evidence, Claim, TaskProfile, etc.)
├── knowledge_base.py      # KB loading and lookup
├── verification.py        # PlausibilityChecker and verification logic
├── output.py              # Output formatters (YAML + Markdown report)
├── prompts.py             # All LLM prompts
├── config.py              # Configuration
├── requirements.txt
├── knowledge_base.yaml    # Pre-seeded + learned knowledge
├── README.md
└── examples/
    ├── montage-ex1/
    ├── montage-ex2/
    └── soykb-157/
```

---

## Technology Stack

| Component | Technology | Purpose |
|-----------|------------|---------|
| Language | Python 3.11+ | Core implementation |
| Agent Framework | LangGraph | Agent workflow orchestration |
| LLM | Claude via LangChain | Reasoning and synthesis |
| Graph Analysis | NetworkX | DAG operations |
| PDF Processing | PyMuPDF | Extract text from papers |
| Web Search | Tavily | External search (requires API key) |
| CLI | Click | Command-line interface |
| Config | PyYAML | Knowledge base and output |

---

## Implementation Phases

### Phase 1: Foundation
- [ ] Set up project structure and dependencies
- [ ] Implement `models.py` (Evidence, Claim, TaskProfile, WorkingMemory)
- [ ] Implement `parser.py` (HyperFlow JSON parser)
- [ ] Implement `analyzer.py` (DAG metrics)
- [ ] Implement `knowledge_base.py` (YAML loading/saving)
- [ ] Create initial `knowledge_base.yaml` with common tools

### Phase 2: Agent Core
- [ ] Implement `prompts.py` (all prompts in one place)
- [ ] Implement `nodes.py`:
  - [ ] `ingest` node
  - [ ] `analyze` node
  - [ ] `plan` node
- [ ] Implement `agent.py` (LangGraph state and basic flow)

### Phase 3: Reasoning Loop
- [ ] Implement `gather` node with evidence collection
- [ ] Implement `synthesize` node with claim formation
- [ ] Implement `verify` node with self-critique
- [ ] Implement `verification.py` (PlausibilityChecker)
- [ ] Implement feedback loop (gather → synthesize → verify cycle)

### Phase 4: Tools & Decision
- [ ] Implement `tools.py`:
  - [ ] Web search tool (Tavily)
  - [ ] PDF extraction tool
- [ ] Implement `decide` node with decision policy
- [ ] Implement `output.py`:
  - [ ] YAML formatter (machine-readable)
  - [ ] Markdown report generator (human-readable)
  - [ ] Reasoning trace formatter

### Phase 5: CLI & Testing
- [ ] Implement `wfplanner.py` CLI
- [ ] Test on montage-ex1
- [ ] Test on montage-ex2
- [ ] Test on soykb-157
- [ ] Write README

---

## Output Formats

The agent generates **two output files**:
1. **YAML** (`recommendations.yaml`) - Machine-readable, for automation
2. **Markdown Report** (`report.md`) - Human-readable, for review

### Human-Readable Report (`report.md`)

```markdown
# Workflow Analysis Report: Soykb157

**Generated:** 2026-01-28 14:30:00 UTC
**Agent Version:** 1.0.0

---

## Executive Summary

| Metric | Value |
|--------|-------|
| Total Tasks | 157 |
| Unique Task Types | 13 |
| Tasks with High-Confidence Profiles | 9 (69%) |
| Tasks Requiring Review | 4 (31%) |
| Materials Analyzed | 2 (workflow.json, soykb-paper.pdf) |

---

## Materials Processed

### workflow.json
- **Tasks:** 157
- **Task Types:** alignment_to_reference, sort_sam, dedup, add_replace, realign_target_creator, indel_realign, haplotype_caller, genotype_gvcfs, select_variants_indel, select_variants_snp, filtering_indel, filtering_snp, combine_variants

### soykb-paper.pdf (10 pages)
- **Title:** PGen: large-scale genomic variations analysis workflow
- **Relevant Sections Found:**
  - Page 2: BWA alignment parameters (-t 2 threads)
  - Page 3: GATK HaplotypeCaller usage
  - Page 4: Memory/CPU requirements table

---

## Task Profiles

### ✅ alignment_to_reference
**Confidence: HIGH (90%)**

| Property | Value | Source |
|----------|-------|--------|
| Tool | BWA | Executable name: bwa-wrapper |
| Category | CPU-bound | Knowledge base + paper confirmation |
| CPU Utilization | ~95% | KB: BWA profile |
| Memory | 8 GB | KB: genome index requirement |

**Evidence:**
1. *Knowledge Base:* "BWA is CPU-intensive, utilizing close to 100% of allocated cores" (reliability: 0.80)
2. *Paper (page 2):* "alignment of reads using BWA with -t 2 threads" (reliability: 0.95)

**Reasoning:**
Task uses bwa-wrapper executable. BWA is a well-known CPU-intensive aligner.
Paper confirms 2 threads used. High confidence from KB match + paper confirmation.

**Recommendation:**
- CPU Request: 2000m (2 cores, matching -t 2)
- CPU Limit: 4000m
- Memory Request: 8Gi
- Memory Limit: 12Gi

---

### ✅ sort_sam
**Confidence: MEDIUM (75%)**

| Property | Value | Source |
|----------|-------|--------|
| Tool | Picard SortSam | Executable args |
| Category | IO-bound | Knowledge base |
| CPU Utilization | ~30% | KB: Picard profile |
| Memory | 8 GB | KB + common practice |

**Evidence:**
1. *Knowledge Base:* "Picard tools are IO-bound for BAM manipulation" (reliability: 0.80)
2. *Paper (page 2):* "Picard Tools is used for sorting" (reliability: 0.95)

**Reasoning:**
Uses picard-wrapper with SortSam.jar. Picard SortSam is IO-bound
(reads BAM, writes sorted BAM). Memory set to 8GB based on KB profile.

**Recommendation:**
- CPU Request: 500m
- CPU Limit: 1000m
- Memory Request: 8Gi
- Memory Limit: 12Gi

---

### ⚠️ unknown_custom_task
**Confidence: LOW (30%) - REQUIRES REVIEW**

| Property | Value | Source |
|----------|-------|--------|
| Tool | Unknown | - |
| Category | Balanced (default) | No evidence |
| CPU Utilization | Unknown | - |
| Memory | Unknown | - |

**Evidence:**
- No information found in knowledge base
- No matches in provided paper
- Web search returned no relevant results

**Reasoning:**
No information found in KB, paper, or web search. Using conservative
defaults. **Manual review or profiling run recommended.**

**Recommendation (Conservative Defaults):**
- CPU Request: 500m
- CPU Limit: 2000m
- Memory Request: 1Gi
- Memory Limit: 4Gi

**⚠️ Warning:** This profile is based on defaults only. Consider:
1. Running a profiling execution to measure actual resource usage
2. Consulting the tool documentation
3. Contacting the workflow author

---

## Verification Summary

| Task | Status | Issues |
|------|--------|--------|
| alignment_to_reference | ✅ Verified | None |
| sort_sam | ✅ Verified | None |
| dedup | ✅ Verified | None |
| haplotype_caller | ✅ Verified | None |
| unknown_custom_task | ⚠️ Uncertain | No evidence found |

---

## Reasoning Trace

<details>
<summary>Click to expand full reasoning trace</summary>

### Step 1: Ingest
- Loaded workflow.json (157 tasks)
- Discovered soykb-paper.pdf (10 pages)
- Extracted text from PDF

### Step 2: Analyze
- Parsed DAG structure
- Found 13 unique task types
- Max parallelism: 50
- Critical path length: 8

### Step 3: Plan
- Checked knowledge base
- Known tasks: 9
- Unknown tasks: 4
- Created research plan for unknown tasks

### Step 4: Gather (alignment_to_reference)
- Found in KB: BWA profile (confidence 0.80)
- Found in paper: BWA usage confirmation (page 2)
- Evidence count: 2

### Step 5: Synthesize (alignment_to_reference)
- Claim: "BWA is CPU-bound with ~95% utilization"
- Evidence: KB + paper
- Confidence: 0.90

### Step 6: Verify (alignment_to_reference)
- Self-critique: No issues found
- Plausibility check: PASS
- Final status: Verified

... (continues for all tasks)

</details>

---

## Knowledge Base Updates

The following updates were made to the knowledge base:

| Action | Task | Details |
|--------|------|---------|
| Added alias | picard-wrapper | Alias of: picard |
| Added alias | gatk-wrapper | Alias of: gatk_haplotypecaller |
| Confirmed | bwa | Confidence increased (paper evidence) |

---

## Recommendations for Review

1. **unknown_custom_task** - No information found. Please provide documentation or run profiling.

2. **Memory estimates** - Based on typical usage. Actual requirements may vary with input data size.

3. **Thread counts** - Paper indicates `-t 2` for BWA. Adjust CPU requests if using different thread counts.

---

*Report generated by WFPlanner Agent v1.0.0*
*For issues or feedback: https://github.com/...*
```

---

## Machine-Readable Output (`recommendations.yaml`)

```yaml
workflow: Soykb157
analyzed_at: "2026-01-28T14:30:00Z"

materials_processed:
  - workflow.json (157 tasks)
  - soykb-paper.pdf (10 pages)

graph_metrics:
  total_tasks: 157
  unique_task_types: 13
  max_parallelism: 50
  critical_path_length: 8

task_profiles:
  alignment_to_reference:
    tool_identified: bwa
    category: CPU_bound
    cpu_util: 0.95
    memory_mb: 8000
    overall_confidence: 0.90
    sources:
      - "knowledge_base:bwa"
      - "paper:soykb-paper.pdf:page2 (confirms BWA usage)"
    reasoning: |
      Task uses bwa-wrapper executable. BWA is a well-known CPU-intensive
      aligner. Paper confirms 2 threads used (-t 2). High confidence from
      KB match + paper confirmation.

  sort_sam:
    tool_identified: picard
    category: IO_bound
    cpu_util: 0.30
    memory_mb: 8000
    overall_confidence: 0.75
    sources:
      - "knowledge_base:picard"
      - "paper:soykb-paper.pdf:page2"
    reasoning: |
      Uses picard-wrapper with SortSam.jar. Picard SortSam is IO-bound
      (reads BAM, writes sorted BAM). Memory set to 8GB based on KB profile.

  haplotype_caller:
    tool_identified: gatk
    category: CPU_bound
    cpu_util: 0.85
    memory_mb: 4000
    overall_confidence: 0.80
    sources:
      - "knowledge_base:gatk_haplotypecaller"
      - "web:https://gatk.broadinstitute.org/..."
    reasoning: |
      Uses gatk-wrapper with HaplotypeCaller. GATK HC is CPU-intensive
      variant caller. KB profile confirmed by official GATK documentation.

  unknown_custom_task:
    category: balanced
    cpu_util: null
    memory_mb: null
    overall_confidence: 0.30
    sources: []
    reasoning: |
      No information found in KB, paper, or web search. Using conservative
      defaults. RECOMMEND: Manual review or profiling run.
    warnings:
      - "Low confidence profile - based on defaults only"

recommendations:
  alignment_to_reference:
    cpu_request: "2000m"
    cpu_limit: "4000m"
    memory_request: "8Gi"
    memory_limit: "12Gi"
    confidence: 0.90
    rationale: |
      CPU-bound task (95% util). Paper shows -t 2 threads, so 2 cores.
      Memory from KB profile (8GB for genome index).

  sort_sam:
    cpu_request: "500m"
    cpu_limit: "1000m"
    memory_request: "8Gi"
    memory_limit: "12Gi"
    confidence: 0.75
    rationale: |
      IO-bound task (30% CPU). Can share CPU. Memory set high for
      sorting large BAM files.

reasoning_trace:
  - step: "plan"
    output: "Identified 13 task types, 4 unknown"
  - step: "gather:alignment_to_reference"
    evidence_count: 3
    sources: ["kb", "paper", "paper"]
  - step: "synthesize:alignment_to_reference"
    claims: 2
    confidence: [0.90, 0.85]
  - step: "verify:alignment_to_reference"
    status: "verified"
    issues: []

knowledge_base_updates:
  - task: "picard-wrapper"
    action: "added_alias"
    alias_of: "picard"
```

---

## CLI Usage

```bash
# Analyze a workflow (generates both report.md and recommendations.yaml)
wfplanner analyze soykb-157/

# Analyze with verbose console output (show reasoning trace)
wfplanner analyze -v montage-ex1/

# Specify output directory
wfplanner analyze soykb-157/ -o ./output/

# Generate only YAML (skip human-readable report)
wfplanner analyze soykb-157/ --format yaml

# Generate only report (skip YAML)
wfplanner analyze soykb-157/ --format report

# Look up a task in knowledge base
wfplanner lookup bwa

# List all known tasks
wfplanner list-known

# Add a task to knowledge base manually
wfplanner add-task mNewTool --category CPU_bound --cpu-util 0.8
```

---

## Environment Variables

```bash
# Required
ANTHROPIC_API_KEY=sk-ant-...

# Required for web search
TAVILY_API_KEY=tvly-...
```

---

## Dependencies (`requirements.txt`)

```
# Agent framework
langgraph>=0.0.40
langchain>=0.1.0
langchain-anthropic>=0.1.0
langchain-community>=0.0.20

# Graph analysis
networkx>=3.0

# PDF processing
pymupdf>=1.23.0

# Web search
tavily-python>=0.3.0

# CLI & utilities
click>=8.0
pyyaml>=6.0
python-dotenv>=1.0.0
```

---

## Success Criteria

1. **Evidence-based**: Every recommendation cites specific sources
2. **Honest uncertainty**: Low-confidence items clearly marked
3. **No hallucinations**: Plausibility checks catch impossible values
4. **Reasoning trace**: Full audit trail of how conclusions were reached
5. **Knowledge reuse**: Recognizes common tools from KB
6. **Paper extraction**: Successfully uses provided PDF papers
7. **Web research**: Falls back to web search for unknown tasks
8. **Works on all examples**: Produces reasonable output for all 3 test workflows
