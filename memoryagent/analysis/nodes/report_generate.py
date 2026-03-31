"""Report generation node for analysis workflow."""

import json
import logging
import time
from typing import Any, Dict

from memoryagent.analysis.state import AnalysisState
from memoryagent.analysis.llm import LLMService

logger = logging.getLogger(__name__)


async def report_generate_node(state: AnalysisState, llm_service: LLMService) -> Dict[str, Any]:
    """
    Generate final analysis report using LLM.

    Cognitive profile (explanation_depth, prefers_step_by_step) adjusts output format.
    """
    start_time = time.time()

    try:
        # Build report generation prompt
        system_prompt = """You are an expert data analyst. Given the original query, plan, and results,
generate a comprehensive analysis report.

Your report should:
1. Answer the original question clearly
2. Explain the approach taken
3. Present key findings
4. Provide actionable insights
5. Use appropriate level of detail

Format your response in markdown with clear sections.
"""

        # Get cognitive preferences
        profile = state.user_profile or {}
        cognitive = profile.get("cognitive", {})
        explanation_depth = cognitive.get("explanation_depth", "medium")
        prefers_step_by_step = cognitive.get("prefers_step_by_step", True)

        # Build results summary
        results_summary = []
        if state.sql_result:
            results_summary.append(
                f"**SQL Results**: {len(state.sql_result)} rows returned"
            )
        if state.python_result:
            results_summary.append(f"**Python Analysis**: Completed successfully")
            results_summary.append(f"```\n{state.python_result[:500]}\n```")

        # Adjust prompt based on preferences
        depth_instruction = {
            "brief": "Keep explanations concise and to the point.",
            "medium": "Provide balanced explanations with key details.",
            "detailed": "Provide comprehensive explanations with full context.",
        }.get(explanation_depth, "Provide balanced explanations.")

        step_instruction = (
            "Include step-by-step breakdown of the analysis." if prefers_step_by_step else ""
        )

        user_prompt = f"""Original Query: {state.query}

Plan: {state.plan}

{' '.join(results_summary) if results_summary else 'No results available'}

Instructions:
- {depth_instruction}
- {step_instruction}

Generate a comprehensive analysis report."""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        # Generate report
        state.report = await llm_service.ainvoke(messages)

        state.add_message("assistant", "Report generated successfully")

        duration = time.time() - start_time
        state.update_timing("report_generate", duration)

        logger.info(f"Report generation completed in {duration:.2f}s")

        return {
            "report": state.report,
        }

    except Exception as e:
        logger.error(f"Error in report_generate_node: {e}")
        state.report = f"Error generating report: {str(e)}"
        state.add_message("system", f"Report generation failed: {str(e)}")
        return {"report": state.report}
