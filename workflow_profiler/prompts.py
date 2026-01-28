"""LLM prompts for Workflow Profiler agent."""

# =============================================================================
# WORKFLOW DESCRIPTION PROMPT
# =============================================================================

WORKFLOW_DESCRIPTION_PROMPT = """You are an expert in scientific computing workflows. Your task is to analyze raw task signatures extracted from a workflow and provide semantic understanding.

## Workflow Metadata
Workflow Name: {workflow_name}
Total Tasks: {total_tasks}
Unique Task Types: {num_task_types}
Max Parallelism: {max_parallelism}
Critical Path Length: {critical_path}

## Task Signatures (Token Frequency Analysis)

The following shows raw task signatures with token frequency analysis. For each task type you'll see:
- **Universal tokens**: Arguments that appear in 100% of instances (these define the task)
- **Common tokens**: Arguments in >50% of instances
- **Variable tokens**: Instance-specific arguments (often file paths)
- **Input/Output files**: Actual file names from workflow connections
- **Raw examples**: Complete argument lists from representative instances

{task_signatures_formatted}

## Your Analysis Task

Use your knowledge of scientific computing tools to interpret these raw signatures. Look at:
1. The executable name (e.g., "bwa-wrapper", "gatk-wrapper", "picard-wrapper")
2. Universal tokens that identify the function (e.g., "mem", "-T HaplotypeCaller", "SortSam.jar")
3. File extensions for domain clues (.bam, .vcf, .sam = genomics; .fits = astronomy)
4. Resource-related parameters (thread counts like "-t 2", memory settings like "MAX_RECORDS_IN_RAM")

Respond in JSON format:
{{
    "domain": "genomics|astronomy|climate|general|etc",
    "workflow_purpose": "brief description of what this workflow accomplishes",
    "pipeline_stages": [
        {{
            "stage_name": "name",
            "description": "what this stage does",
            "tasks_in_stage": ["task_type_1", "task_type_2"]
        }}
    ],
    "task_descriptions": {{
        "task_type_name": {{
            "software": "name of the tool (e.g., BWA, GATK, Picard, samtools)",
            "function": "specific function being called (e.g., mem, HaplotypeCaller, SortSam)",
            "description": "what this task does in the pipeline",
            "expected_characteristics": {{
                "cpu_intensity": "high|medium|low",
                "memory_intensity": "high|medium|low",
                "io_intensity": "high|medium|low",
                "is_parallelizable": true|false
            }},
            "resource_hints": ["any resource hints from the arguments (thread counts, memory settings, etc.)"],
            "search_keywords": ["keywords for researching this tool's resource requirements"]
        }}
    }},
    "workflow_characteristics": {{
        "is_embarrassingly_parallel": true|false,
        "dominant_resource": "cpu|memory|io|balanced",
        "bottleneck_tasks": ["task types likely to be bottlenecks"],
        "notes": "any additional observations"
    }}
}}

## Interpretation Guidelines

- Universal tokens like "-T HaplotypeCaller" indicate GATK HaplotypeCaller
- Universal tokens like "mem" with executable "bwa-wrapper" indicate BWA-MEM alignment
- Tokens like "-t 2" or "-nt 4" indicate thread counts
- Tokens like "MAX_RECORDS_IN_RAM=500000" indicate Picard memory tuning
- File patterns like "*.bam" indicate BAM files (aligned sequences)
- File patterns like "*.vcf" indicate VCF files (variant calls)

Be specific about the tools and their functions based on the token patterns you observe."""


# =============================================================================
# TASK IDENTIFICATION PROMPT
# =============================================================================

TASK_IDENTIFICATION_PROMPT = """You are analyzing a scientific workflow to identify the computational tools used.

Given a task from the workflow with the following information:
- Task name: {task_name}
- Task type: {task_type}
- Executable: {executable}
- Configuration: {config}

Your job is to:
1. Identify the actual computational tool being used (e.g., BWA, GATK, samtools, mProject)
2. Determine what domain this tool belongs to (genomics, astronomy, general, etc.)
3. Provide a brief description of what this task does

Respond in JSON format:
{{
    "tool_name": "identified tool name or null if unknown",
    "confidence": 0.0-1.0,
    "domain": "domain name",
    "description": "brief description of what the task does",
    "reasoning": "why you identified this tool"
}}

Be conservative - if you're not sure, say so. Do not hallucinate tool names."""


# =============================================================================
# RESEARCH PLANNING PROMPT
# =============================================================================

RESEARCH_PLANNING_PROMPT = """You are a research planner for a scientific workflow analysis agent.

You need to plan research to understand the resource requirements of the following task types:
{task_types}

For each task type, we need to determine:
1. CPU utilization pattern (is it CPU-intensive?)
2. Memory requirements (typical memory usage)
3. I/O pattern (read-heavy, write-heavy, balanced)
4. Typical runtime characteristics

Available information sources:
- Provided materials (papers, documentation) in the workflow directory
- Knowledge base of common scientific tools
- Web search for documentation and benchmarks

For each task, create specific research questions. Be precise about what information would help determine resource allocation.

Respond in JSON format:
{{
    "research_plan": [
        {{
            "task_type": "task name",
            "questions": [
                {{
                    "question": "specific research question",
                    "information_type": "cpu_usage|memory_usage|io_pattern|description",
                    "search_strategy": "where to look for this information",
                    "required_confidence": 0.5-0.9
                }}
            ],
            "priority": "high|medium|low"
        }}
    ]
}}"""


# =============================================================================
# MATERIAL ANALYSIS PROMPT
# =============================================================================

MATERIAL_ANALYSIS_PROMPT = """You are analyzing a document to extract QUANTITATIVE resource requirements for computational tools.

Document type: {material_type}
Document path: {material_path}

Content (excerpt):
{content}

We are looking for information about these task types:
{task_types}

FOCUS ON extracting specific, quantitative information:
1. Memory requirements (e.g., "requires 4GB RAM", "-Xmx8g", "uses ~16GB for human genome")
2. CPU/thread counts (e.g., "-t 4 threads", "uses 8 cores", "single-threaded")
3. I/O patterns (e.g., "streams input", "loads index into memory", "high disk I/O")
4. Performance benchmarks (e.g., "processes 1GB in 10 minutes")
5. Resource recommendations (e.g., "recommend 32GB for WGS")

DO NOT extract:
- General descriptions of what the tool does (we already know this)
- Information not related to resource usage
- Vague statements without specific numbers

For each finding, you MUST provide an EXACT QUOTE from the document.

Respond in JSON format:
{{
    "findings": [
        {{
            "task_type": "which task this relates to",
            "information_type": "memory_requirement|cpu_threads|io_pattern|benchmark|configuration",
            "content": "the extracted information with specific numbers",
            "quote": "EXACT quote from document - REQUIRED, not paraphrased",
            "page_or_section": "where in the document",
            "confidence": 0.0-1.0,
            "reasoning": "why this number is reliable for resource allocation"
        }}
    ],
    "tools_mentioned": ["list of tool names mentioned"],
    "document_relevance": 0.0-1.0
}}

CRITICAL: Only report findings with specific quantitative information.
Skip vague statements like "uses significant memory" - we need actual numbers."""


# =============================================================================
# WEB SEARCH QUERY GENERATION
# =============================================================================

WEB_SEARCH_QUERY_PROMPT = """Generate search queries to find resource requirement information for a scientific computing tool.

Tool/Task: {task_type}
Domain: {domain}
Information needed: {information_type}

Generate 2-3 specific search queries that would help find:
- Official documentation about the tool's resource requirements
- Benchmark results or performance studies
- Configuration recommendations for cluster/cloud deployment

Respond in JSON format:
{{
    "queries": [
        {{
            "query": "the search query string",
            "expected_source_type": "official_docs|benchmark|tutorial|forum",
            "rationale": "why this query should help"
        }}
    ]
}}

Focus on queries that would return authoritative sources."""


# =============================================================================
# EVIDENCE SYNTHESIS PROMPT
# =============================================================================

EVIDENCE_SYNTHESIS_PROMPT = """You are synthesizing evidence about a computational task's resource requirements.

Task: {task_type}
Domain: {domain}

Evidence collected:
{evidence_list}

Knowledge base information (if available):
{kb_info}

Synthesize this evidence to determine:
1. Resource category (CPU_bound, IO_bound, memory_bound, balanced)
2. Estimated CPU utilization (0.0-1.0)
3. Estimated memory requirements (in MB)
4. I/O pattern (read_heavy, write_heavy, balanced)

IMPORTANT: You MUST cite your sources with specific URLs or references. Every claim must be backed by evidence.

Consider:
- Source reliability (peer-reviewed > official docs > web content)
- Consistency between sources
- Any contradictions that need to be noted

Respond in JSON format:
{{
    "synthesis": {{
        "category": "CPU_bound|IO_bound|memory_bound|balanced|unknown",
        "cpu_util": {{
            "estimate": 0.0-1.0,
            "confidence": 0.0-1.0,
            "range_low": 0.0-1.0,
            "range_high": 0.0-1.0,
            "evidence": "Quote the specific evidence that supports this estimate",
            "sources_used": ["URL or reference for each source, e.g., 'https://gatk.broadinstitute.org/...'"]
        }},
        "memory_mb": {{
            "estimate": number,
            "confidence": 0.0-1.0,
            "range_low": number,
            "range_high": number,
            "evidence": "Quote the specific evidence (e.g., '-Xmx4g in documentation')",
            "sources_used": ["URL or reference for each source"]
        }},
        "io_pattern": {{
            "pattern": "read_heavy|write_heavy|balanced",
            "confidence": 0.0-1.0,
            "evidence": "Quote specific evidence about I/O behavior",
            "reasoning": "why this pattern, citing sources"
        }},
        "overall_confidence": 0.0-1.0,
        "contradictions": ["list any conflicting evidence with source URLs"],
        "gaps": ["what information is still missing"],
        "reasoning": "explanation citing specific sources (e.g., 'According to [URL], the tool uses...')"
    }}
}}

Be conservative with confidence scores. If evidence is weak or contradictory, reflect that.
ALWAYS include URLs or specific references - do not make claims without citing sources."""


# =============================================================================
# SELF-CRITIQUE PROMPT
# =============================================================================

SELF_CRITIQUE_PROMPT = """You are a critical reviewer checking the validity of resource requirement claims.

Task: {task_type}
Claim being reviewed:
{claim}

Evidence supporting this claim:
{evidence}

Review this claim for:

1. **Logical Consistency**: Does the claim make sense given the task type?
   - CPU-bound tasks should have high CPU utilization
   - I/O-bound tasks typically have lower CPU but higher memory for buffering
   - Memory requirements should be plausible for the domain

2. **Evidence Quality**: Is the evidence sufficient?
   - Does the evidence include specific URLs or references?
   - Is it from reliable sources (official docs, peer-reviewed papers)?
   - Is it specific to this tool/version?
   - Are there contradicting sources?
   - Does the evidence actually support the claim, or is it tangentially related?

3. **Plausibility**: Are the numbers reasonable?
   - CPU utilization must be 0.0-1.0
   - Memory should be realistic (not 1GB for a simple script, not 1TB for typical genomics)
   - I/O patterns should match the tool's function

4. **Source Verification**:
   - Are the cited URLs valid and relevant?
   - Does the quoted content match what's in the source?
   - Could this be hallucinated information?

Respond in JSON format:
{{
    "review": {{
        "logical_consistency": {{
            "score": 0.0-1.0,
            "issues": ["list of issues if any"]
        }},
        "evidence_quality": {{
            "score": 0.0-1.0,
            "issues": ["list of issues - be specific about what evidence is missing or weak"],
            "missing_sources": ["what additional sources would strengthen this claim"]
        }},
        "plausibility": {{
            "score": 0.0-1.0,
            "issues": ["list of issues if any"]
        }},
        "overall_validity": 0.0-1.0,
        "recommended_action": "accept|revise|reject|need_more_evidence",
        "suggested_revisions": ["if revise, what changes - be specific"],
        "confidence_adjustment": -0.3 to 0.0,
        "reasoning": "concise explanation citing specific evidence gaps or strengths"
    }}
}}

Be skeptical but fair. Flag genuine concerns, don't create false issues.
IMPORTANT: If the evidence doesn't include specific URLs or direct quotes from documentation, that's a significant weakness."""


# =============================================================================
# RECOMMENDATION GENERATION PROMPT
# =============================================================================

RECOMMENDATION_PROMPT = """You are generating Kubernetes resource recommendations for a workflow task.

Task: {task_type}
Profile:
{profile}

Verification results:
{verification}

Workflow context:
- Total tasks of this type: {task_count}
- Max parallelism in workflow: {max_parallelism}
- Workflow domain: {domain}

Generate resource recommendations considering:
1. CPU request/limit based on utilization pattern
2. Memory request/limit with safety margin
3. Whether this task benefits from clustering

Resource sizing guidelines:
- CPU request = typical utilization × baseline (e.g., 0.8 × 1000m = 800m)
- CPU limit = peak utilization with headroom (typically 2-4x request)
- Memory request = typical usage with 20% margin
- Memory limit = peak usage with 50% margin or 2x request
- Use millicores for CPU (e.g., "500m", "2000m")
- Use Mi/Gi for memory (e.g., "512Mi", "4Gi")

Respond in JSON format:
{{
    "recommendation": {{
        "cpu_request": "value with unit",
        "cpu_limit": "value with unit",
        "memory_request": "value with unit",
        "memory_limit": "value with unit",
        "confidence": 0.0-1.0,
        "rationale": "explanation of choices",
        "warnings": ["any caveats or concerns"],
        "scaling_notes": "notes about parallelization"
    }}
}}

Be conservative when confidence is low - recommend more resources rather than risk OOM kills."""


# =============================================================================
# FINAL DECISION PROMPT
# =============================================================================

FINAL_DECISION_PROMPT = """You are making final resource allocation decisions for a scientific workflow.

Workflow: {workflow_name}
Domain: {domain}

Task Profiles:
{profiles}

Verification Summary:
{verification_summary}

Workflow Metrics:
- Total tasks: {total_tasks}
- Unique task types: {unique_types}
- Max parallelism: {max_parallelism}
- Critical path length: {critical_path}

For each task type, confirm or adjust the recommendations considering:
1. The overall workflow resource envelope
2. Co-location opportunities (tasks that run together)
3. Conservative defaults for uncertain profiles

IMPORTANT: Your rationale MUST cite specific evidence. Include:
- URLs to documentation or benchmarks that informed the decision
- Specific quotes or data points (e.g., "GATK docs recommend -Xmx4g")
- References to evidence gathered during research

Also provide:
- Overall workflow resource summary
- Key warnings or limitations
- Suggested monitoring points

Respond in JSON format:
{{
    "decisions": {{
        "task_type_name": {{
            "cpu_request": "value with unit (e.g., '2000m')",
            "cpu_limit": "value with unit (e.g., '4000m')",
            "memory_request": "value with unit (e.g., '4Gi')",
            "memory_limit": "value with unit (e.g., '8Gi')",
            "confidence": 0.0-1.0,
            "rationale": "Explanation citing evidence (e.g., 'Based on GATK docs (https://...) recommending -Xmx4g, setting memory to 4Gi with 8Gi limit for safety')",
            "key_evidence": ["List of URLs or references that support this recommendation"]
        }}
    }},
    "workflow_summary": {{
        "total_cpu_at_peak": "estimate with calculation",
        "total_memory_at_peak": "estimate with calculation",
        "resource_efficiency_notes": "observations",
        "key_bottlenecks": ["task types that may bottleneck"]
    }},
    "warnings": ["task-specific warnings - DO NOT repeat same warning for every task"],
    "monitoring_suggestions": ["what to watch for"]
}}

CRITICAL: Use proper Kubernetes resource units:
- CPU: millicores (e.g., "500m", "2000m", "4000m")
- Memory: Mi or Gi (e.g., "512Mi", "4Gi", "8Gi")
Do NOT use percentages for cpu_request/limit."""


# =============================================================================
# ERROR RECOVERY PROMPT
# =============================================================================

ERROR_RECOVERY_PROMPT = """You encountered an error while researching a task's resource requirements.

Task: {task_type}
Error: {error}
Current state: {state}

Determine the best recovery strategy:
1. Retry with different approach
2. Use default/conservative values
3. Skip and document uncertainty

Consider:
- How critical is this task to the workflow?
- Do we have any partial information?
- What are safe defaults for this domain?

Respond in JSON format:
{{
    "strategy": "retry|use_defaults|skip",
    "reasoning": "why this strategy",
    "default_values": {{
        "cpu_request": "value if using defaults",
        "memory_request": "value if using defaults"
    }},
    "retry_approach": "if retry, what to try differently",
    "confidence": 0.0-1.0,
    "warning": "warning message for the user"
}}"""


# =============================================================================
# GITHUB ANALYSIS PROMPT
# =============================================================================

GITHUB_ANALYSIS_PROMPT = """You are analyzing GitHub repository information to extract resource requirements for a computational tool.

Tool name: {tool_name}
Repository: {repo_name}
Repository description: {repo_description}

README Content (excerpt):
{readme_content}

Related Issues (discussing resources/performance):
{issues_content}

Extract any information relevant to Kubernetes resource allocation:
1. Memory requirements (RAM needed, typical usage)
2. CPU/threading behavior (number of threads, CPU-bound vs I/O-bound)
3. Performance characteristics (benchmarks, typical runtimes)
4. Resource recommendations from the documentation or issues

Look for:
- Explicit memory requirements (e.g., "requires 8GB RAM", "uses ~4GB for human genome")
- Threading/parallelism info (e.g., "-t threads", "uses OpenMP", "single-threaded")
- I/O patterns (e.g., "I/O intensive", "streaming", "loads index into memory")
- Warnings about resource usage (e.g., "will fail with less than 4GB")
- Benchmark results or performance reports

Respond in JSON format:
{{
    "findings": [
        {{
            "information_type": "memory_usage|cpu_usage|io_pattern|threading|performance",
            "content": "the extracted information",
            "quote": "exact quote from source if available",
            "source": "readme|issue|description",
            "confidence": 0.0-1.0,
            "reasoning": "why this is relevant and reliable"
        }}
    ],
    "tool_characteristics": {{
        "is_multithreaded": true|false|null,
        "default_threads": number or null,
        "memory_estimate_mb": number or null,
        "is_memory_intensive": true|false|null,
        "is_io_intensive": true|false|null
    }},
    "overall_confidence": 0.0-1.0,
    "notes": "any additional observations"
}}

Be precise and conservative. Only report information explicitly stated or clearly implied in the sources."""
