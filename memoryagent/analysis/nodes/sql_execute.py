"""SQL execution node for analysis workflow."""

import logging
import sqlite3
import time
from typing import Any, Dict

from memoryagent.analysis.state import AnalysisState
from memoryagent.config.settings import Settings, get_settings

logger = logging.getLogger(__name__)


async def sql_execute_node(state: AnalysisState, settings: Settings) -> Dict[str, Any]:
    """
    Execute SQL query against SQLite and return results.

    Includes error handling with retry support.
    """
    start_time = time.time()

    try:
        if not state.generated_sql:
            raise ValueError("No SQL query generated")

        # Connect to database
        conn = sqlite3.connect(str(settings.database_url.replace("sqlite:///", "")))
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        # Execute query
        try:
            cursor.execute(state.generated_sql)

            # Fetch results
            rows = cursor.fetchall()
            state.sql_result = [dict(row) for row in rows]

            # Get column names if not already set
            if not state.sql_columns and state.sql_result:
                state.sql_columns = list(state.sql_result[0].keys())

            state.add_message(
                "assistant", f"SQL executed: returned {len(state.sql_result)} rows"
            )

            logger.info(f"SQL execution completed: {len(state.sql_result)} rows")

        except sqlite3.Error as e:
            state.sql_error = f"SQL execution error: {str(e)}"
            state.retry_count += 1
            logger.error(f"SQL error: {e}")

            # Check if we should retry
            if state.retry_count < settings.analysis.max_sql_retries:
                state.add_message("system", f"SQL failed (attempt {state.retry_count}), will retry")
            else:
                state.add_message("system", f"SQL failed after {state.retry_count} attempts")

        finally:
            conn.close()

        duration = time.time() - start_time
        state.update_timing("sql_execute", duration)

        return {
            "sql_result": state.sql_result,
            "sql_error": state.sql_error,
            "retry_count": state.retry_count,
        }

    except Exception as e:
        logger.error(f"Error in sql_execute_node: {e}")
        state.sql_error = str(e)
        state.add_message("system", f"SQL execution failed: {str(e)}")
        return {"sql_error": state.sql_error}
