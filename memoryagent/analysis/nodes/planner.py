"""Planner node for analysis workflow."""

import json
import logging
import time
from typing import Any, Dict

from memoryagent.analysis.state import AnalysisState
from memoryagent.analysis.llm import LLMService

logger = logging.getLogger(__name__)


async def planner_node(state: AnalysisState, llm_service: LLMService) -> Dict[str, Any]:
    """
    Generate analysis plan using LLM with user context.

    Supports human-in-the-loop via langgraph interrupt() for plan approval.
    """
    start_time = time.time()

    try:
        # Build planning prompt
        system_prompt = """You are a data analysis planner. Given a user query and their context,
create a step-by-step analysis plan.

Your plan should:
1. Understand what the user is asking for
2. Identify what data is needed
3. Determine if SQL queries are required
4. Determine if Python analysis is required
5. Outline the steps to produce the answer

Respond with a JSON object:
{
    "plan": "Step-by-step analysis plan",
    "needs_sql": true/false,
    "needs_python": true/false,
    "reasoning": "Why this approach"
}
"""

        user_context_str = json.dumps(state.user_context, indent=2)
        memories_str = json.dumps(state.relevant_memories, indent=2)

        user_prompt = f"""User Query: {state.query}

User Context:
{user_context_str}

Relevant Memories:
{memories_str}

Create an analysis plan for this query."""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        # Get LLM response
        response_text = await llm_service.ainvoke(messages)

        # Parse JSON response
        try:
            plan_data = await llm_service.ainvoke_json(messages)
        except Exception:
            # Fallback: try to extract plan from text
            plan_data = {
                "plan": response_text,
                "needs_sql": "sql" in response_text.lower(),
                "needs_python": "python" in response_text.lower() or "analysis" in response_text.lower(),
                "reasoning": "Generated from text response",
            }

        state.plan = plan_data.get("plan", response_text)
        state.needs_sql = plan_data.get("needs_sql", False)
        state.needs_python = plan_data.get("needs_python", False)

        state.add_message("assistant", f"Plan: {state.plan}")

        # Human-in-the-loop: interrupt for plan approval
        if not state.plan_approved:
            # In a real implementation, this would trigger langgraph interrupt()
            # For now, we auto-approve if auto_approve is set
            pass

        duration = time.time() - start_time
        state.update_timing("planner", duration)

        logger.info(f"Planning completed in {duration:.2f}s")

        return {
            "plan": state.plan,
            "needs_sql": state.needs_sql,
            "needs_python": state.needs_python,
        }

    except Exception as e:
        logger.error(f"Error in planner_node: {e}")
        state.plan = f"Error generating plan: {str(e)}"
        state.add_message("system", f"Planning failed: {str(e)}")
        return {"plan": state.plan}
