"""Python generation node for analysis workflow."""

import json
import logging
import time
from typing import Any, Dict

from memoryagent.analysis.state import AnalysisState
from memoryagent.analysis.llm import LLMService

logger = logging.getLogger(__name__)


async def python_generate_node(state: AnalysisState, llm_service: LLMService) -> Dict[str, Any]:
    """
    Generate Python analysis code using LLM based on SQL results.

    Creates Python code for data analysis, visualization, or further processing.
    """
    start_time = time.time()

    try:
        # Build Python generation prompt
        system_prompt = """You are an expert Python data analyst. Given query context and SQL results,
generate Python code to analyze the data and produce insights.

Rules:
- Use pandas for data manipulation
- Use standard libraries (no external dependencies)
- Print results clearly
- Handle edge cases
- Include brief comments

Respond with a JSON object:
{
    "code": "Python code here",
    "description": "What this code does"
}
"""

        # Prepare data summary
        data_summary = ""
        if state.sql_result:
            sample_size = min(3, len(state.sql_result))
            data_summary = f"SQL Results ({len(state.sql_result)} rows):\n"
            data_summary += json.dumps(state.sql_result[:sample_size], indent=2)
            if len(state.sql_result) > sample_size:
                data_summary += f"\n... and {len(state.sql_result) - sample_size} more rows"

        # Get cognitive preferences
        profile = state.user_profile or {}
        cognitive = profile.get("cognitive", {})
        prefers_step_by_step = cognitive.get("prefers_step_by_step", True)
        code_preference = cognitive.get("code_examples_preference", 0.7)

        user_prompt = f"""Original Query: {state.query}

Plan: {state.plan}

{data_summary if data_summary else 'No SQL results available'}

User Preferences:
- Step-by-step: {prefers_step_by_step}
- Code preference: {code_preference:.2f}

Generate Python code to analyze this data and provide insights."""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        # Parse JSON response
        try:
            python_data = await llm_service.ainvoke_json(messages)
            state.generated_python = python_data.get("code")
            description = python_data.get("description", "")
        except Exception:
            # Fallback: extract code from text
            response_text = await llm_service.ainvoke(messages)
            import re

            code_match = re.search(r"```python\s*(.*?)\s*```", response_text, re.DOTALL)
            if code_match:
                state.generated_python = code_match.group(1).strip()
            else:
                state.generated_python = response_text

            description = "Generated from text response"

        state.add_message("assistant", f"Python generated: {description}")

        duration = time.time() - start_time
        state.update_timing("python_generate", duration)

        logger.info(f"Python generation completed in {duration:.2f}s")

        return {
            "generated_python": state.generated_python,
        }

    except Exception as e:
        logger.error(f"Error in python_generate_node: {e}")
        state.python_error = str(e)
        state.add_message("system", f"Python generation failed: {str(e)}")
        return {"python_error": state.python_error}
