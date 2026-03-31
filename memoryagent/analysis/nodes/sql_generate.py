"""SQL generation node for analysis workflow."""

import json
import logging
import time
from typing import Any, Dict

from memoryagent.analysis.state import AnalysisState
from memoryagent.analysis.llm import LLMService
from memoryagent.analysis.rag import RAGService

logger = logging.getLogger(__name__)


async def sql_generate_node(
    state: AnalysisState,
    llm_service: LLMService,
    rag_service: RAGService,
) -> Dict[str, Any]:
    """
    Generate SQL query using LLM with behavioral profile and RAG metadata.
    """
    start_time = time.time()

    try:
        # Get business metadata from RAG
        business_context = await rag_service.get_business_metadata(state.query)

        # Build SQL generation prompt
        system_prompt = """You are an expert SQL query generator. Given a user question and database schema,
generate a valid SQL query to answer the question.

Rules:
- Use proper SQL syntax (SQLite-compatible)
- Use appropriate JOINs when needed
- Include column aliases for clarity
- Add LIMIT for large result sets
- Consider user's preferred complexity level

Respond with a JSON object:
{
    "sql": "SELECT query here",
    "explanation": "What this query does",
    "columns": ["col1", "col2", ...]
}
"""

        # Get behavioral preferences
        profile = state.user_profile or {}
        behavioral = profile.get("behavioral", {})
        frequent_tables = behavioral.get("frequent_tables", [])
        sql_preference = behavioral.get("sql_complexity_preference", "medium")

        user_prompt = f"""Question: {state.query}

Database Context:
{business_context}

User Preferences:
- Frequent tables: {', '.join(frequent_tables) if frequent_tables else 'None'}
- SQL complexity preference: {sql_preference}

Generate a SQL query to answer this question."""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        # Parse JSON response
        try:
            sql_data = await llm_service.ainvoke_json(messages)
            state.generated_sql = sql_data.get("sql")
            explanation = sql_data.get("explanation", "")
            state.sql_columns = sql_data.get("columns", [])
        except Exception:
            # Fallback: extract SQL from text
            response_text = await llm_service.ainvoke(messages)
            import re

            sql_match = re.search(r"```sql\s*(.*?)\s*```", response_text, re.DOTALL)
            if sql_match:
                state.generated_sql = sql_match.group(1).strip()
            else:
                # Look for SELECT statements
                select_match = re.search(
                    r"SELECT.*?(?:;|$)", response_text, re.IGNORECASE | re.DOTALL
                )
                state.generated_sql = select_match.group(0).strip() if select_match else response_text

            explanation = "Generated from text response"
            state.sql_columns = []

        state.add_message("assistant", f"SQL generated: {explanation}")

        duration = time.time() - start_time
        state.update_timing("sql_generate", duration)

        logger.info(f"SQL generation completed in {duration:.2f}s")

        return {
            "generated_sql": state.generated_sql,
            "sql_columns": state.sql_columns,
        }

    except Exception as e:
        logger.error(f"Error in sql_generate_node: {e}")
        state.sql_error = str(e)
        state.add_message("system", f"SQL generation failed: {str(e)}")
        return {"sql_error": state.sql_error}
