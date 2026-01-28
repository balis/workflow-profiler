"""LangGraph agent definition for Workflow Profiler."""

from typing import TypedDict, Annotated, Optional, Any
from pathlib import Path

from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
import networkx as nx

from .models import (
    TaskProfile, Recommendation, Material, GraphMetrics,
    WorkingMemory, ResearchQuestion, Claim
)
from .nodes import (
    ingest_node,
    describe_node,
    analyze_node,
    plan_node,
    gather_node,
    synthesize_node,
    verify_node,
    decide_node,
    should_continue_research,
)


# =============================================================================
# STATE DEFINITION
# =============================================================================

class AgentState(TypedDict, total=False):
    """
    State for the Workflow Profiler agent.

    The state flows through the verified reasoning loop:
    INGEST → DESCRIBE → ANALYZE → PLAN → GATHER → SYNTHESIZE → VERIFY → DECIDE
    """
    # Input
    workflow_path: str

    # Ingest outputs
    graph: Any  # nx.DiGraph (can't type properly due to serialization)
    metadata: dict
    task_types: dict[str, list[str]]
    task_info: dict[str, dict]  # Rich task info (executable, function, params)
    materials: list[Material]

    # Describe outputs (LLM-generated workflow understanding)
    workflow_description: dict  # LLM's semantic understanding of the workflow
    graph_metrics: GraphMetrics
    domain: str

    # Analyze outputs
    tool_matches: dict[str, Any]  # task_type -> KBToolProfile

    # Plan outputs
    research_questions: list[ResearchQuestion]
    tasks_needing_research: list[str]

    # Gather outputs
    evidence_gathered: dict[str, list[Any]]  # task_type -> [Evidence]
    research_iteration: int

    # Synthesize outputs
    task_profiles: dict[str, TaskProfile]
    claims: dict[str, list[Claim]]

    # Verify outputs
    verified_profiles: dict[str, TaskProfile]
    verification_results: dict[str, dict]

    # Decide outputs
    recommendations: dict[str, Recommendation]
    final_report: dict

    # Control flow
    current_phase: str
    working_memory: WorkingMemory
    error: Optional[str]

    # Configuration
    use_knowledge_base: bool


# =============================================================================
# GRAPH CONSTRUCTION
# =============================================================================

def create_agent_graph() -> StateGraph:
    """
    Create the LangGraph state graph for the Workflow Profiler agent.

    The graph implements the verified reasoning loop:

    INGEST: Parse workflow, discover materials, extract task info
        ↓
    DESCRIBE: LLM analyzes workflow structure and describes each task
        ↓
    ANALYZE: Match KB tools using semantic understanding
        ↓
    PLAN: Create research questions
        ↓
    GATHER: Collect evidence from materials, web, and GitHub
        ↓ (loop if needed)
    SYNTHESIZE: Create task profiles from evidence
        ↓
    VERIFY: Self-critique and plausibility check
        ↓
    DECIDE: Generate final recommendations

    Returns:
        Compiled StateGraph
    """
    # Create the graph
    workflow = StateGraph(AgentState)

    # Add nodes
    workflow.add_node("ingest", ingest_node)
    workflow.add_node("describe", describe_node)
    workflow.add_node("analyze", analyze_node)
    workflow.add_node("plan", plan_node)
    workflow.add_node("gather", gather_node)
    workflow.add_node("synthesize", synthesize_node)
    workflow.add_node("verify", verify_node)
    workflow.add_node("decide", decide_node)

    # Define edges (the reasoning loop)
    workflow.set_entry_point("ingest")

    workflow.add_edge("ingest", "describe")
    workflow.add_edge("describe", "analyze")
    workflow.add_edge("analyze", "plan")
    workflow.add_edge("plan", "gather")

    # Conditional edge: gather can loop back or proceed
    workflow.add_conditional_edges(
        "gather",
        should_continue_research,
        {
            "gather": "gather",  # Loop back for more research
            "synthesize": "synthesize",  # Proceed to synthesis
        }
    )

    workflow.add_edge("synthesize", "verify")
    workflow.add_edge("verify", "decide")
    workflow.add_edge("decide", END)

    return workflow.compile()


# =============================================================================
# AGENT RUNNER
# =============================================================================

class WorkflowProfilerAgent:
    """
    Workflow Profiler Agent for analyzing HyperFlow workflows and
    recommending Kubernetes resource allocations.
    """

    def __init__(self, use_knowledge_base: bool = True):
        self.graph = create_agent_graph()
        self.use_knowledge_base = use_knowledge_base

    def run(self, workflow_path: str | Path) -> dict:
        """
        Run the agent on a workflow.

        Args:
            workflow_path: Path to the workflow.json file

        Returns:
            Final report with recommendations
        """
        workflow_path = Path(workflow_path)

        if not workflow_path.exists():
            raise FileNotFoundError(f"Workflow not found: {workflow_path}")

        # Initialize state
        initial_state: AgentState = {
            "workflow_path": str(workflow_path),
            "current_phase": "ingest",
            "use_knowledge_base": self.use_knowledge_base,
        }

        # Run the graph
        final_state = self.graph.invoke(initial_state)

        return final_state.get("final_report", {})

    def run_with_callbacks(
        self,
        workflow_path: str | Path,
        on_phase: Optional[callable] = None,
        on_error: Optional[callable] = None,
    ) -> dict:
        """
        Run the agent with progress callbacks.

        Args:
            workflow_path: Path to the workflow.json file
            on_phase: Callback(phase_name, state) called at each phase
            on_error: Callback(error) called on errors

        Returns:
            Final report with recommendations
        """
        workflow_path = Path(workflow_path)

        if not workflow_path.exists():
            raise FileNotFoundError(f"Workflow not found: {workflow_path}")

        initial_state: AgentState = {
            "workflow_path": str(workflow_path),
            "current_phase": "ingest",
            "use_knowledge_base": self.use_knowledge_base,
        }

        try:
            # Stream through the graph to get phase updates
            # Keep track of the final state as we stream
            final_state = {}
            for state in self.graph.stream(initial_state):
                if on_phase:
                    # Extract current phase from state
                    for node_name, node_state in state.items():
                        if isinstance(node_state, dict):
                            phase = node_state.get("current_phase", node_name)
                            on_phase(phase, node_state)
                # Update final_state with each streamed chunk
                for node_name, node_state in state.items():
                    if isinstance(node_state, dict):
                        final_state.update(node_state)

            return final_state.get("final_report", {})

        except Exception as e:
            if on_error:
                on_error(e)
            raise


def run_agent(workflow_path: str | Path) -> dict:
    """
    Convenience function to run the agent.

    Args:
        workflow_path: Path to workflow.json

    Returns:
        Final report dict
    """
    agent = WorkflowProfilerAgent()
    return agent.run(workflow_path)


# =============================================================================
# MAIN (for testing)
# =============================================================================

if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python agent.py <workflow_path>")
        sys.exit(1)

    workflow_path = sys.argv[1]

    def progress_callback(phase: str, state: dict):
        print(f"  → Phase: {phase}")

    print(f"Running Workflow Profiler agent on: {workflow_path}")
    print("-" * 50)

    agent = WorkflowProfilerAgent()
    try:
        report = agent.run_with_callbacks(
            workflow_path,
            on_phase=progress_callback,
        )

        print("-" * 50)
        print("Analysis complete!")
        print(f"Workflow: {report.get('workflow_name', 'unknown')}")
        print(f"Domain: {report.get('domain', 'unknown')}")
        print(f"Task types analyzed: {report.get('unique_task_types', 0)}")
        print(f"Recommendations generated: {len(report.get('recommendations', {}))}")

    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)
