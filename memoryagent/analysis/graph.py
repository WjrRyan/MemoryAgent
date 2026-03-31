"""Analysis workflow graph builder using LangGraph."""

import logging
from typing import Any, Callable, Dict, Literal

from langgraph.graph import StateGraph
from langgraph.checkpoint.sqlite import SqliteSaver

from memoryagent.analysis.state import AnalysisState
from memoryagent.analysis.nodes.memory_injection import memory_injection_node
from memoryagent.analysis.nodes.planner import planner_node
from memoryagent.analysis.nodes.sql_generate import sql_generate_node
from memoryagent.analysis.nodes.sql_execute import sql_execute_node
from memoryagent.analysis.nodes.python_generate import python_generate_node
from memoryagent.analysis.nodes.python_execute import python_execute_node
from memoryagent.analysis.nodes.report_generate import report_generate_node
from memoryagent.analysis.nodes.memory_update import memory_update_node
from memoryagent.analysis.llm import LLMService
from memoryagent.analysis.rag import RAGService
from memoryagent.config.settings import Settings, get_settings
from memoryagent.memory.manager import MemoryManager
from memoryagent.profile.pipeline import ProfilePipeline

logger = logging.getLogger(__name__)


def should_run_sql(state: AnalysisState) -> Literal["sql_generate", "report_generate"]:
    """Router function to determine if SQL generation should run."""
    if state.needs_sql and not state.sql_error:
        return "sql_generate"
    return "report_generate"


def should_run_python(
    state: AnalysisState,
) -> Literal["python_generate", "report_generate"]:
    """Router function to determine if Python generation should run."""
    if state.needs_python and state.sql_result and not state.python_error:
        return "python_generate"
    return "report_generate"


def build_analysis_graph(
    settings: Settings,
    memory_manager: MemoryManager,
    profile_pipeline: ProfilePipeline,
    llm_service: LLMService,
    rag_service: RAGService,
) -> StateGraph:
    """
    Build the analysis workflow graph with all nodes and conditional edges.

    Creates a StateGraph with:
    - Memory injection (context loading)
    - Planner (plan generation with human-in-the-loop)
    - SQL generation and execution (conditional)
    - Python generation and execution (conditional)
    - Report generation
    - Memory update (profile and memory storage)

    Uses SqliteSaver for checkpointing.
    """
    # Create state graph
    workflow = StateGraph(AnalysisState)

    # Add all nodes with their dependencies
    workflow.add_node(
        "memory_injection",
        lambda s: memory_injection_node(s, memory_manager, profile_pipeline),
    )
    workflow.add_node("planner", lambda s: planner_node(s, llm_service))
    workflow.add_node(
        "sql_generate", lambda s: sql_generate_node(s, llm_service, rag_service)
    )
    workflow.add_node("sql_execute", lambda s: sql_execute_node(s, settings))
    workflow.add_node("python_generate", lambda s: python_generate_node(s, llm_service))
    workflow.add_node("python_execute", lambda s: python_execute_node(s, settings))
    workflow.add_node("report_generate", lambda s: report_generate_node(s, llm_service))
    workflow.add_node(
        "memory_update",
        lambda s: memory_update_node(s, memory_manager, profile_pipeline),
    )

    # Set entry point
    workflow.set_entry_point("memory_injection")

    # Add edges: memory_injection -> planner
    workflow.add_edge("memory_injection", "planner")

    # Add conditional edge: planner -> [sql_generate, report_generate]
    workflow.add_conditional_edges(
        "planner",
        should_run_sql,
        {
            "sql_generate": "sql_generate",
            "report_generate": "report_generate",
        },
    )

    # Add edge: sql_generate -> sql_execute
    workflow.add_edge("sql_generate", "sql_execute")

    # Add conditional edge: sql_execute -> [python_generate, report_generate]
    workflow.add_conditional_edges(
        "sql_execute",
        should_run_python,
        {
            "python_generate": "python_generate",
            "report_generate": "report_generate",
        },
    )

    # Add edge: python_generate -> python_execute
    workflow.add_edge("python_generate", "python_execute")

    # Add edge: python_execute -> report_generate
    workflow.add_edge("python_execute", "report_generate")

    # Add edge: report_generate -> memory_update
    workflow.add_edge("report_generate", "memory_update")

    # Set finish point
    workflow.set_finish_point("memory_update")

    # Add checkpointer if enabled
    if settings.analysis.enable_checkpointing:
        checkpointer = SqliteSaver.from_conn_string(str(settings.database_url))
        workflow = workflow.compile(checkpointer=checkpointer)
        logger.info("Analysis graph compiled with checkpointing")
    else:
        workflow = workflow.compile()
        logger.info("Analysis graph compiled without checkpointing")

    return workflow


# Global graph instance
_analysis_graph = None


def get_analysis_graph(
    settings: Settings,
    memory_manager: MemoryManager,
    profile_pipeline: ProfilePipeline,
    llm_service: LLMService,
    rag_service: RAGService,
) -> StateGraph:
    """Get or create analysis graph instance."""
    global _analysis_graph
    if _analysis_graph is None:
        _analysis_graph = build_analysis_graph(
            settings, memory_manager, profile_pipeline, llm_service, rag_service
        )
    return _analysis_graph
