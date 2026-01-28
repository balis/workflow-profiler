"""LangGraph node implementations for Workflow Profiler agent."""

import json
from typing import Any
from pathlib import Path

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from .tracer import get_callbacks, set_trace_context, clear_trace_context
from .models import (
    Evidence, Claim, TaskProfile, Recommendation,
    Material, GraphMetrics, WorkingMemory, ResearchQuestion,
    ResourceCategory, VerificationStatus
)
from .parser import (
    parse_workflow, extract_task_types,
    compute_graph_metrics, discover_materials, extract_task_signatures_for_llm
)
from .knowledge_base import get_knowledge_base, KBToolProfile
from .tools import (
    load_material, web_search, extract_pdf_sections,
    create_evidence_from_material, create_evidence_from_web, create_evidence_from_kb,
    github_research_tool, create_evidence_from_github
)
from .verification import PlausibilityChecker, verify_task_profile
from .prompts import (
    WORKFLOW_DESCRIPTION_PROMPT,
    MATERIAL_ANALYSIS_PROMPT,
    WEB_SEARCH_QUERY_PROMPT,
    EVIDENCE_SYNTHESIS_PROMPT,
    SELF_CRITIQUE_PROMPT,
    FINAL_DECISION_PROMPT,
    GITHUB_ANALYSIS_PROMPT,
)
from .config import (
    DEFAULT_MODEL, GOOGLE_API_KEY,
    MAX_RESEARCH_ITERATIONS, MIN_CONFIDENCE_THRESHOLD, HIGH_CONFIDENCE_THRESHOLD,
    DEFAULT_CPU_REQUEST, DEFAULT_CPU_LIMIT, DEFAULT_MEMORY_REQUEST, DEFAULT_MEMORY_LIMIT,
)


def get_llm() -> ChatGoogleGenerativeAI:
    """Get the LLM instance."""
    return ChatGoogleGenerativeAI(
        model=DEFAULT_MODEL,
        google_api_key=GOOGLE_API_KEY,
        max_output_tokens=4096,
    )


def parse_json_response(response: str) -> dict:
    """Extract JSON from LLM response, handling markdown code blocks."""
    # Try to find JSON in code block
    if "```json" in response:
        start = response.find("```json") + 7
        end = response.find("```", start)
        if end > start:
            response = response[start:end]
    elif "```" in response:
        start = response.find("```") + 3
        end = response.find("```", start)
        if end > start:
            response = response[start:end]

    # Clean up and parse
    response = response.strip()
    try:
        return json.loads(response)
    except json.JSONDecodeError:
        return {}


# =============================================================================
# NODE: INGEST
# =============================================================================

def ingest_node(state: dict) -> dict:
    """
    Ingest workflow and discover materials.

    Input state:
        - workflow_path: Path to workflow.json

    Output state updates:
        - graph: NetworkX DiGraph
        - metadata: Workflow metadata
        - task_types: Dict of task types to process names
        - materials: List of discovered materials
        - working_memory: Initialized WorkingMemory

    Note: task_info is now extracted in describe_node using token frequency
    analysis (workflow_extractor) instead of hard-coded pattern matching.
    """
    workflow_path = state["workflow_path"]

    # Parse workflow
    graph, metadata = parse_workflow(workflow_path)

    # Extract task types (by name)
    task_types = extract_task_types(graph)

    # Discover materials in workflow directory
    workflow_dir = Path(workflow_path).parent
    materials_raw = discover_materials(workflow_dir)

    # Load material contents
    materials = []
    for mat_dict in materials_raw:
        material = load_material(mat_dict)
        materials.append(material)

    # Initialize working memory
    working_memory = WorkingMemory()
    working_memory.add_trace("ingest", {
        "workflow": metadata.get("name", "unknown"),
        "tasks_found": len(graph.nodes),
        "unique_types": len(task_types),
        "materials_found": len(materials),
    })

    return {
        "graph": graph,
        "metadata": metadata,
        "task_types": task_types,
        "materials": materials,
        "working_memory": working_memory,
        "current_phase": "describe",
    }


# =============================================================================
# NODE: DESCRIBE
# =============================================================================

def describe_node(state: dict) -> dict:
    """
    Use LLM to describe the workflow and understand what each task does.

    This is a crucial first step that provides semantic understanding of the
    workflow, which informs all subsequent research and analysis.

    Uses token frequency analysis from workflow_extractor to provide the LLM
    with domain-agnostic task signatures. The LLM interprets semantics using
    its broad knowledge of scientific computing tools.

    Input state:
        - workflow_path: Path to workflow.json
        - graph: NetworkX DiGraph
        - metadata: Workflow metadata
        - task_types: Dict of task types to process names

    Output state updates:
        - workflow_description: LLM-generated workflow description
        - domain: Detected workflow domain (updated from description)
        - graph_metrics: GraphMetrics (computed here to include in description)
        - task_signatures: Raw TaskSignature objects for later use
    """
    workflow_path = state["workflow_path"]
    graph = state["graph"]
    metadata = state["metadata"]
    task_types = state["task_types"]
    working_memory = state["working_memory"]

    llm = get_llm()
    callbacks = get_callbacks()

    # Compute graph metrics
    graph_metrics = compute_graph_metrics(graph)

    # Extract task signatures using token frequency analysis
    # This provides LLM-ready formatted output
    signatures, formatted_signatures, task_info = extract_task_signatures_for_llm(
        workflow_path, max_examples=3
    )

    # Create prompt with the new format
    prompt = WORKFLOW_DESCRIPTION_PROMPT.format(
        workflow_name=metadata.get("name", "unknown"),
        total_tasks=graph_metrics.total_tasks,
        num_task_types=len(task_types),
        max_parallelism=graph_metrics.max_parallelism,
        critical_path=graph_metrics.critical_path_length,
        task_signatures_formatted=formatted_signatures,
    )

    try:
        set_trace_context("describe/workflow_analysis")
        response = llm.invoke([HumanMessage(content=prompt)], config={"callbacks": callbacks})
        clear_trace_context()
        description = parse_json_response(response.content)

        # Extract domain from description
        domain = description.get("domain", "general")

        working_memory.add_trace("describe", {
            "domain": domain,
            "workflow_purpose": description.get("workflow_purpose", ""),
            "task_descriptions_count": len(description.get("task_descriptions", {})),
            "pipeline_stages": len(description.get("pipeline_stages", [])),
            "signatures_extracted": len(signatures),
        })

    except Exception as e:
        description = {
            "domain": "general",
            "workflow_purpose": "Unknown - description failed",
            "task_descriptions": {},
            "error": str(e),
        }
        domain = "general"
        working_memory.add_trace("describe_error", {"error": str(e)})

    return {
        "workflow_description": description,
        "domain": domain,
        "graph_metrics": graph_metrics,
        "task_info": task_info,  # Updated with new format
        "working_memory": working_memory,
        "current_phase": "analyze",
    }


# =============================================================================
# NODE: ANALYZE
# =============================================================================

def analyze_node(state: dict) -> dict:
    """
    Analyze workflow structure and match tools from knowledge base.

    Input state:
        - graph: NetworkX DiGraph
        - task_types: Dict of task types
        - graph_metrics: GraphMetrics (from describe phase)
        - domain: Detected domain (from describe phase)
        - workflow_description: LLM-generated description

    Output state updates:
        - tool_matches: Dict of task_type -> KBToolProfile (if found)
    """
    task_types = state["task_types"]
    working_memory = state["working_memory"]
    graph_metrics = state["graph_metrics"]  # Already computed in describe phase
    domain = state.get("domain", "general")  # Already set in describe phase
    workflow_description = state.get("workflow_description", {})

    # Look up tools in knowledge base (unless disabled)
    use_kb = state.get("use_knowledge_base", True)
    tool_matches = {}

    if use_kb:
        kb = get_knowledge_base()
        # Get task descriptions from workflow description to improve matching
        task_descriptions = workflow_description.get("task_descriptions", {})

        for task_type in task_types.keys():
            # Try to match by task name first
            profile = kb.lookup(task_type)

            # If no match, try to match by the software name from description
            if not profile and task_type in task_descriptions:
                software = task_descriptions[task_type].get("software", "")
                if software:
                    profile = kb.lookup(software)

            if profile:
                tool_matches[task_type] = profile

    working_memory.add_trace("analyze", {
        "total_tasks": graph_metrics.total_tasks,
        "unique_types": graph_metrics.unique_task_types,
        "max_parallelism": graph_metrics.max_parallelism,
        "critical_path": graph_metrics.critical_path_length,
        "kb_matches": len(tool_matches),
        "domain": domain,
    })

    return {
        "tool_matches": tool_matches,
        "working_memory": working_memory,
        "current_phase": "plan",
    }


# =============================================================================
# NODE: PLAN
# =============================================================================

def plan_node(state: dict) -> dict:
    """
    Create research plan for unknown tasks.

    Input state:
        - task_types: Dict of task types
        - tool_matches: KB matches
        - materials: Available materials

    Output state updates:
        - research_questions: List of ResearchQuestion
        - tasks_needing_research: List of task types
    """
    task_types = state["task_types"]
    tool_matches = state.get("tool_matches", {})
    materials = state.get("materials", [])
    working_memory = state["working_memory"]

    # Identify tasks needing research
    tasks_needing_research = []
    for task_type in task_types.keys():
        if task_type not in tool_matches:
            tasks_needing_research.append(task_type)
        else:
            # Even matched tasks might need research if confidence is low
            profile = tool_matches[task_type]
            if profile.confidence < HIGH_CONFIDENCE_THRESHOLD:
                tasks_needing_research.append(task_type)

    # Create research questions
    research_questions = []

    for task_type in tasks_needing_research:
        # Standard questions for each task
        research_questions.extend([
            ResearchQuestion(
                question=f"What is the typical CPU utilization pattern for {task_type}?",
                task_type=task_type,
                information_type="cpu_usage",
                required_confidence=MIN_CONFIDENCE_THRESHOLD,
                search_strategy="Check materials, then KB, then web search",
            ),
            ResearchQuestion(
                question=f"What is the typical memory requirement for {task_type}?",
                task_type=task_type,
                information_type="memory_usage",
                required_confidence=MIN_CONFIDENCE_THRESHOLD,
                search_strategy="Check materials, then KB, then web search",
            ),
            ResearchQuestion(
                question=f"What is the I/O pattern (read/write heavy) for {task_type}?",
                task_type=task_type,
                information_type="io_pattern",
                required_confidence=MIN_CONFIDENCE_THRESHOLD,
                search_strategy="Check materials, then KB, then web search",
            ),
        ])

    working_memory.questions_pending = research_questions
    working_memory.add_trace("plan", {
        "tasks_needing_research": tasks_needing_research,
        "questions_created": len(research_questions),
        "materials_available": len(materials),
    })

    return {
        "research_questions": research_questions,
        "tasks_needing_research": tasks_needing_research,
        "working_memory": working_memory,
        "current_phase": "gather",
        "research_iteration": 0,
    }


# =============================================================================
# NODE: GATHER
# =============================================================================

def gather_node(state: dict) -> dict:
    """
    Gather evidence from materials, web search, and GitHub.

    Uses workflow_description to search for the correct software and functions,
    not just the task names (which may be workflow-specific).

    Input state:
        - research_questions: Questions to answer
        - materials: Available materials
        - tasks_needing_research: Tasks to research
        - workflow_description: LLM-generated description with software names

    Output state updates:
        - evidence_gathered: Dict of task_type -> [Evidence]
    """
    materials = state.get("materials", [])
    tasks_needing_research = state.get("tasks_needing_research", [])
    working_memory = state["working_memory"]
    domain = state.get("domain", "general")
    workflow_description = state.get("workflow_description", {})
    task_descriptions = workflow_description.get("task_descriptions", {})

    llm = get_llm()
    callbacks = get_callbacks()
    evidence_gathered = state.get("evidence_gathered", {})

    # Phase 1: Search materials
    for material in materials:
        if not material.content or material.content.startswith("[Error"):
            continue

        # Use LLM to analyze material for relevant information
        prompt = MATERIAL_ANALYSIS_PROMPT.format(
            material_type=material.material_type,
            material_path=material.path,
            content=material.content[:8000],  # Limit content size
            task_types=", ".join(tasks_needing_research),
        )

        try:
            set_trace_context(f"gather/material_analysis:{Path(material.path).name}")
            response = llm.invoke([HumanMessage(content=prompt)], config={"callbacks": callbacks})
            clear_trace_context()
            findings = parse_json_response(response.content)

            for finding in findings.get("findings", []):
                task_type = finding.get("task_type", "general")
                if task_type not in evidence_gathered:
                    evidence_gathered[task_type] = []

                evidence = create_evidence_from_material(
                    content=finding.get("content", ""),
                    material=material,
                    extraction_method=finding.get("quote", "") and "direct_quote" or "summary",
                )
                evidence.reliability = finding.get("confidence", 0.5)

                evidence_gathered[task_type].append(evidence)
                working_memory.add_evidence(task_type, evidence)

        except Exception as e:
            working_memory.add_trace("gather_error", {
                "material": material.path,
                "error": str(e),
            })

    # Phase 2: Web search for tasks still lacking evidence
    for task_type in tasks_needing_research:
        current_evidence = evidence_gathered.get(task_type, [])

        # Skip if we already have good evidence
        if len(current_evidence) >= 3:
            continue

        # Get software name and search keywords from workflow description
        task_desc = task_descriptions.get(task_type, {})
        software_name = task_desc.get("software", task_type)
        function_name = task_desc.get("function", "")
        search_keywords = task_desc.get("search_keywords", [])

        # Build search term: prefer software + function over task name
        if function_name:
            search_term = f"{software_name} {function_name}"
        else:
            search_term = software_name

        # Generate search queries using the software/function name
        query_prompt = WEB_SEARCH_QUERY_PROMPT.format(
            task_type=f"{search_term} ({task_type})" if search_term != task_type else task_type,
            domain=domain,
            information_type="resource requirements",
        )

        try:
            set_trace_context(f"gather/search_query:{task_type}")
            response = llm.invoke([HumanMessage(content=query_prompt)], config={"callbacks": callbacks})
            clear_trace_context()
            query_data = parse_json_response(response.content)

            for query_info in query_data.get("queries", [])[:2]:  # Limit queries
                query = query_info.get("query", f"{search_term} resource requirements")

                # Perform web search
                results = web_search(query)

                for result in results[:3]:  # Limit results per query
                    evidence = create_evidence_from_web(
                        content=result.get("content", ""),
                        url=result.get("url", ""),
                        is_authoritative="docs" in result.get("url", "").lower(),
                    )

                    if task_type not in evidence_gathered:
                        evidence_gathered[task_type] = []
                    evidence_gathered[task_type].append(evidence)
                    working_memory.add_evidence(task_type, evidence)

        except Exception as e:
            working_memory.add_trace("gather_web_error", {
                "task_type": task_type,
                "error": str(e),
            })

    # Phase 3: GitHub research for tasks still lacking evidence
    for task_type in tasks_needing_research:
        current_evidence = evidence_gathered.get(task_type, [])

        # Skip if we already have enough evidence
        if len(current_evidence) >= 4:
            continue

        # Get software name from workflow description for better GitHub search
        task_desc = task_descriptions.get(task_type, {})
        software_name = task_desc.get("software", task_type)

        try:
            # Perform GitHub research using software name (e.g., "BWA" instead of "alignment_to_reference")
            github_result = github_research_tool(software_name)

            if github_result.get("error"):
                # Try with task_type as fallback if software name failed
                if software_name != task_type:
                    github_result = github_research_tool(task_type)

                if github_result.get("error"):
                    working_memory.add_trace("gather_github_skip", {
                        "task_type": task_type,
                        "software": software_name,
                        "reason": github_result["error"],
                    })
                    continue

            # Analyze GitHub content with LLM
            readme_content = github_result.get("readme", "No README found")[:6000]
            issues_content = "\n\n".join([
                f"Issue: {issue.get('title', 'No title')}\n{issue.get('body', '')[:500]}"
                for issue in github_result.get("issues", [])[:3]
            ]) or "No relevant issues found"

            best_repo = github_result.get("best_repo", {})

            prompt = GITHUB_ANALYSIS_PROMPT.format(
                tool_name=f"{software_name} (used for {task_type})",
                repo_name=best_repo.get("full_name", "unknown"),
                repo_description=best_repo.get("description", "No description"),
                readme_content=readme_content,
                issues_content=issues_content,
            )

            set_trace_context(f"gather/github_analysis:{task_type}")
            response = llm.invoke([HumanMessage(content=prompt)], config={"callbacks": callbacks})
            clear_trace_context()
            analysis = parse_json_response(response.content)

            # Create evidence from findings
            for finding in analysis.get("findings", []):
                source_type = finding.get("source", "readme")
                source_url = best_repo.get("url", "")

                evidence = create_evidence_from_github(
                    content=finding.get("content", ""),
                    source_url=source_url,
                    source_type=source_type,
                )
                evidence.reliability = finding.get("confidence", 0.5) * 0.85  # Scale by GitHub reliability

                if task_type not in evidence_gathered:
                    evidence_gathered[task_type] = []
                evidence_gathered[task_type].append(evidence)
                working_memory.add_evidence(task_type, evidence)

            working_memory.add_trace("gather_github", {
                "task_type": task_type,
                "repo": best_repo.get("full_name", ""),
                "findings_count": len(analysis.get("findings", [])),
            })

        except Exception as e:
            working_memory.add_trace("gather_github_error", {
                "task_type": task_type,
                "error": str(e),
            })

    working_memory.add_trace("gather", {
        "evidence_count": sum(len(v) for v in evidence_gathered.values()),
        "tasks_with_evidence": len(evidence_gathered),
    })

    return {
        "evidence_gathered": evidence_gathered,
        "working_memory": working_memory,
        "current_phase": "synthesize",
    }


# =============================================================================
# NODE: SYNTHESIZE
# =============================================================================

def synthesize_node(state: dict) -> dict:
    """
    Synthesize evidence into task profiles.

    Input state:
        - evidence_gathered: Dict of task_type -> [Evidence]
        - tool_matches: KB tool matches
        - domain: Workflow domain

    Output state updates:
        - task_profiles: Dict of task_type -> TaskProfile
        - claims: Dict of task_type -> [Claim]
    """
    evidence_gathered = state.get("evidence_gathered", {})
    tool_matches = state.get("tool_matches", {})
    task_types = state["task_types"]
    domain = state.get("domain", "general")
    working_memory = state["working_memory"]

    llm = get_llm()
    callbacks = get_callbacks()
    task_profiles = {}
    claims = {}

    for task_type in task_types.keys():
        evidence_list = evidence_gathered.get(task_type, [])
        kb_profile = tool_matches.get(task_type)

        # Format evidence for prompt
        evidence_text = "\n".join([
            f"- Source: {e.source_ref}\n  Content: {e.content}\n  Reliability: {e.reliability:.0%}"
            for e in evidence_list
        ]) if evidence_list else "No evidence collected"

        # Format KB info
        kb_text = ""
        if kb_profile:
            kb_text = (
                f"Tool: {kb_profile.name}\n"
                f"Category: {kb_profile.category}\n"
                f"CPU: {kb_profile.cpu_util}\n"
                f"Memory: {kb_profile.memory_mb} MB\n"
                f"Confidence: {kb_profile.confidence:.0%}"
            )
        else:
            kb_text = "No knowledge base match"

        # Use LLM to synthesize
        prompt = EVIDENCE_SYNTHESIS_PROMPT.format(
            task_type=task_type,
            domain=domain,
            evidence_list=evidence_text,
            kb_info=kb_text,
        )

        try:
            set_trace_context(f"synthesize/profile:{task_type}")
            response = llm.invoke([HumanMessage(content=prompt)], config={"callbacks": callbacks})
            clear_trace_context()
            synthesis = parse_json_response(response.content).get("synthesis", {})

            # Create TaskProfile from synthesis
            category_str = synthesis.get("category", "unknown")
            try:
                category = ResourceCategory(category_str)
            except ValueError:
                category = ResourceCategory.UNKNOWN

            cpu_data = synthesis.get("cpu_util", {})
            memory_data = synthesis.get("memory_mb", {})
            io_data = synthesis.get("io_pattern", {})

            profile = TaskProfile(
                task_type=task_type,
                tool_identified=kb_profile.name if kb_profile else None,
                category=category,
                cpu_util=cpu_data.get("estimate"),
                cpu_util_confidence=cpu_data.get("confidence", 0.0),
                memory_mb=memory_data.get("estimate"),
                memory_confidence=memory_data.get("confidence", 0.0),
                io_pattern=io_data.get("pattern"),
                description=synthesis.get("reasoning", ""),
                sources=cpu_data.get("sources_used", []) + memory_data.get("sources_used", []),
                overall_confidence=synthesis.get("overall_confidence", 0.0),
                warnings=synthesis.get("contradictions", []) + synthesis.get("gaps", []),
                reasoning=synthesis.get("reasoning", ""),
            )

            # Create claims for verification
            task_claims = []
            if cpu_data.get("estimate") is not None:
                task_claims.append(Claim(
                    statement=f"CPU utilization for {task_type} is approximately {cpu_data['estimate']:.0%}",
                    evidence=evidence_list,
                    confidence=cpu_data.get("confidence", 0.0),
                    reasoning=synthesis.get("reasoning", ""),
                ))
            if memory_data.get("estimate") is not None:
                task_claims.append(Claim(
                    statement=f"Memory requirement for {task_type} is approximately {memory_data['estimate']} MB",
                    evidence=evidence_list,
                    confidence=memory_data.get("confidence", 0.0),
                    reasoning=synthesis.get("reasoning", ""),
                ))

            task_profiles[task_type] = profile
            claims[task_type] = task_claims

        except Exception as e:
            # Fallback to KB profile or defaults
            if kb_profile:
                task_profiles[task_type] = kb_profile.to_task_profile(task_type)
            else:
                task_profiles[task_type] = TaskProfile(
                    task_type=task_type,
                    category=ResourceCategory.UNKNOWN,
                    warnings=[f"Synthesis failed: {str(e)}"],
                )
            claims[task_type] = []

            working_memory.add_trace("synthesize_error", {
                "task_type": task_type,
                "error": str(e),
            })

    working_memory.add_trace("synthesize", {
        "profiles_created": len(task_profiles),
        "claims_created": sum(len(c) for c in claims.values()),
    })

    return {
        "task_profiles": task_profiles,
        "claims": claims,
        "working_memory": working_memory,
        "current_phase": "verify",
    }


# =============================================================================
# NODE: VERIFY
# =============================================================================

def verify_node(state: dict) -> dict:
    """
    Verify synthesized profiles using self-critique and plausibility checks.

    Input state:
        - task_profiles: Dict of task_type -> TaskProfile
        - claims: Dict of task_type -> [Claim]
        - domain: Workflow domain

    Output state updates:
        - verified_profiles: Dict of task_type -> TaskProfile (verified)
        - verification_results: Dict of task_type -> verification details
    """
    task_profiles = state["task_profiles"]
    claims = state.get("claims", {})
    domain = state.get("domain", "general")
    working_memory = state["working_memory"]

    llm = get_llm()
    callbacks = get_callbacks()
    checker = PlausibilityChecker()

    verified_profiles = {}
    verification_results = {}

    for task_type, profile in task_profiles.items():
        task_claims = claims.get(task_type, [])

        # Step 1: Plausibility check
        plausibility = checker.check_profile(profile, domain)

        # Step 2: LLM self-critique for each claim
        critique_issues = []
        for claim in task_claims:
            evidence_text = "\n".join([
                f"- {e.source_ref}: {e.content[:200]}..."
                for e in claim.evidence[:3]
            ])

            prompt = SELF_CRITIQUE_PROMPT.format(
                task_type=task_type,
                claim=claim.statement,
                evidence=evidence_text,
            )

            try:
                set_trace_context(f"verify/self_critique:{task_type}")
                response = llm.invoke([HumanMessage(content=prompt)], config={"callbacks": callbacks})
                clear_trace_context()
                review = parse_json_response(response.content).get("review", {})

                validity = review.get("overall_validity", 0.5)
                if validity < 0.5:
                    critique_issues.append({
                        "claim": claim.statement,
                        "issues": review.get("suggested_revisions", []),
                        "action": review.get("recommended_action", "revise"),
                    })

                # Update claim status
                if review.get("recommended_action") == "accept":
                    claim.verification_status = VerificationStatus.VERIFIED
                elif review.get("recommended_action") == "reject":
                    claim.verification_status = VerificationStatus.CONTRADICTED
                else:
                    claim.verification_status = VerificationStatus.UNCERTAIN

                # Adjust confidence based on critique
                adj = review.get("confidence_adjustment", 0.0)
                claim.confidence = max(0.0, min(1.0, claim.confidence + adj))

            except Exception as e:
                critique_issues.append({
                    "claim": claim.statement,
                    "issues": [f"Critique failed: {str(e)}"],
                    "action": "uncertain",
                })

        # Step 3: Apply verification results to profile
        verified_profile = verify_task_profile(profile, domain)

        # Note: We don't add self-critique suggested_revisions to warnings.
        # Those are internal guidance for improving claims, not user-facing warnings.
        # The plausibility check warnings from verify_task_profile are sufficient.

        verified_profiles[task_type] = verified_profile
        verification_results[task_type] = {
            "plausibility": {
                "is_plausible": plausibility.is_plausible,
                "issues": plausibility.issues,
                "warnings": plausibility.warnings,
            },
            "critique_issues": critique_issues,
            "final_confidence": verified_profile.overall_confidence,
        }

    working_memory.add_trace("verify", {
        "profiles_verified": len(verified_profiles),
        "issues_found": sum(
            len(v.get("plausibility", {}).get("issues", []))
            for v in verification_results.values()
        ),
    })

    return {
        "verified_profiles": verified_profiles,
        "verification_results": verification_results,
        "working_memory": working_memory,
        "current_phase": "decide",
    }


# =============================================================================
# NODE: DECIDE
# =============================================================================

def decide_node(state: dict) -> dict:
    """
    Make final resource allocation decisions.

    Input state:
        - verified_profiles: Verified task profiles
        - verification_results: Verification details
        - graph_metrics: Workflow metrics
        - domain: Workflow domain

    Output state updates:
        - recommendations: Dict of task_type -> Recommendation
        - final_report: Summary report dict
    """
    verified_profiles = state["verified_profiles"]
    verification_results = state.get("verification_results", {})
    graph_metrics = state["graph_metrics"]
    metadata = state.get("metadata", {})
    task_types = state["task_types"]
    domain = state.get("domain", "general")
    working_memory = state["working_memory"]

    llm = get_llm()
    callbacks = get_callbacks()
    recommendations = {}

    # Format profiles for final decision prompt
    profiles_text = "\n\n".join([
        f"Task: {task_type}\n"
        f"  Category: {profile.category.value}\n"
        f"  CPU: {profile.cpu_util:.0%} (confidence: {profile.cpu_util_confidence:.0%})\n"
        f"  Memory: {profile.memory_mb} MB (confidence: {profile.memory_confidence:.0%})\n"
        f"  I/O: {profile.io_pattern or 'unknown'}\n"
        f"  Overall confidence: {profile.overall_confidence:.0%}\n"
        f"  Warnings: {', '.join(profile.warnings) if profile.warnings else 'None'}"
        for task_type, profile in verified_profiles.items()
        if profile.cpu_util is not None or profile.memory_mb is not None
    ])

    verification_text = "\n".join([
        f"{task_type}: confidence={results.get('final_confidence', 0):.0%}, "
        f"issues={len(results.get('plausibility', {}).get('issues', []))}"
        for task_type, results in verification_results.items()
    ])

    # Use LLM for final decisions
    prompt = FINAL_DECISION_PROMPT.format(
        workflow_name=metadata.get("name", "unknown"),
        domain=domain,
        profiles=profiles_text,
        verification_summary=verification_text,
        total_tasks=graph_metrics.total_tasks,
        unique_types=graph_metrics.unique_task_types,
        max_parallelism=graph_metrics.max_parallelism,
        critical_path=graph_metrics.critical_path_length,
    )

    try:
        set_trace_context("decide/final_recommendations")
        response = llm.invoke([HumanMessage(content=prompt)], config={"callbacks": callbacks})
        clear_trace_context()
        decisions = parse_json_response(response.content)

        # Create recommendations from LLM decisions
        for task_type, decision in decisions.get("decisions", {}).items():
            # Get task-specific warnings, not workflow-level warnings
            task_warnings = decision.get("warnings", [])
            if not task_warnings:
                # Fall back to key_evidence if no warnings
                task_warnings = []

            recommendations[task_type] = Recommendation(
                task_type=task_type,
                cpu_request=decision.get("cpu_request", DEFAULT_CPU_REQUEST),
                cpu_limit=decision.get("cpu_limit", DEFAULT_CPU_LIMIT),
                memory_request=decision.get("memory_request", DEFAULT_MEMORY_REQUEST),
                memory_limit=decision.get("memory_limit", DEFAULT_MEMORY_LIMIT),
                confidence=decision.get("confidence", 0.5),
                rationale=decision.get("rationale", ""),
                warnings=task_warnings,
                # Store key evidence if provided
                sources=decision.get("key_evidence", []),
            )

        workflow_summary = decisions.get("workflow_summary", {})

    except Exception as e:
        working_memory.add_trace("decide_error", {"error": str(e)})
        workflow_summary = {"error": str(e)}

        # Fallback: create recommendations from profiles
        for task_type, profile in verified_profiles.items():
            recommendations[task_type] = _create_fallback_recommendation(
                task_type, profile
            )

    # Ensure all task types have recommendations
    for task_type in task_types.keys():
        if task_type not in recommendations:
            profile = verified_profiles.get(task_type, TaskProfile(task_type=task_type))
            recommendations[task_type] = _create_fallback_recommendation(
                task_type, profile
            )

    working_memory.add_trace("decide", {
        "recommendations_made": len(recommendations),
        "workflow_summary": workflow_summary,
    })

    # Build final report
    final_report = {
        "workflow_name": metadata.get("name", "unknown"),
        "domain": domain,
        "total_tasks": graph_metrics.total_tasks,
        "unique_task_types": graph_metrics.unique_task_types,
        "max_parallelism": graph_metrics.max_parallelism,
        "critical_path_length": graph_metrics.critical_path_length,
        "recommendations": {
            task_type: rec.to_dict() for task_type, rec in recommendations.items()
        },
        "profiles": {
            task_type: profile.to_dict() for task_type, profile in verified_profiles.items()
        },
        "workflow_summary": workflow_summary,
        "reasoning_trace": working_memory.reasoning_trace,
    }

    return {
        "recommendations": recommendations,
        "final_report": final_report,
        "working_memory": working_memory,
        "current_phase": "complete",
    }


def _create_fallback_recommendation(task_type: str, profile: TaskProfile) -> Recommendation:
    """Create a fallback recommendation when LLM decision fails."""
    # Convert profile values to K8s resource strings
    if profile.cpu_util is not None:
        cpu_request = f"{int(profile.cpu_util * 1000)}m"
        cpu_limit = f"{int(profile.cpu_util * 2000)}m"
    else:
        cpu_request = DEFAULT_CPU_REQUEST
        cpu_limit = DEFAULT_CPU_LIMIT

    if profile.memory_mb is not None:
        memory_request = f"{int(profile.memory_mb)}Mi"
        memory_limit = f"{int(profile.memory_mb * 1.5)}Mi"
    else:
        memory_request = DEFAULT_MEMORY_REQUEST
        memory_limit = DEFAULT_MEMORY_LIMIT

    return Recommendation(
        task_type=task_type,
        cpu_request=cpu_request,
        cpu_limit=cpu_limit,
        memory_request=memory_request,
        memory_limit=memory_limit,
        confidence=profile.overall_confidence,
        rationale=f"Based on {profile.category.value} profile" if profile.category != ResourceCategory.UNKNOWN else "Using conservative defaults",
        warnings=profile.warnings + ["Fallback recommendation - verify manually"],
    )


# =============================================================================
# NODE: SHOULD CONTINUE (conditional edge)
# =============================================================================

def should_continue_research(state: dict) -> str:
    """
    Determine if more research is needed.

    Returns:
        "gather" to continue research, "synthesize" to proceed
    """
    research_iteration = state.get("research_iteration", 0)
    evidence_gathered = state.get("evidence_gathered", {})
    tasks_needing_research = state.get("tasks_needing_research", [])

    # Check iteration limit
    if research_iteration >= MAX_RESEARCH_ITERATIONS:
        return "synthesize"

    # Check if we have enough evidence
    tasks_lacking_evidence = []
    for task_type in tasks_needing_research:
        evidence = evidence_gathered.get(task_type, [])
        if len(evidence) < 2:
            tasks_lacking_evidence.append(task_type)

    if not tasks_lacking_evidence:
        return "synthesize"

    # Continue research
    return "gather"
