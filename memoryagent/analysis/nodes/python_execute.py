"""Python execution node for analysis workflow."""

import logging
import subprocess
import time
from typing import Any, Dict

from memoryagent.analysis.state import AnalysisState
from memoryagent.config.settings import Settings, get_settings

logger = logging.getLogger(__name__)


async def python_execute_node(state: AnalysisState, settings: Settings) -> Dict[str, Any]:
    """
    Execute Python code in subprocess with timeout.

    Captures stdout as result and handles errors.
    """
    start_time = time.time()

    try:
        if not state.generated_python:
            raise ValueError("No Python code generated")

        # Prepare execution script
        script = f"""import sys
import json
import pandas as pd

# SQL results available as global
sql_results = {state.sql_result if state.sql_result else []}

try:
{state.generated_python}
except Exception as e:
    print(f"Error: {{str(e)}}", file=sys.stderr)
    sys.exit(1)
"""

        # Execute in subprocess with timeout
        result = subprocess.run(
            ["python3", "-c", script],
            capture_output=True,
            text=True,
            timeout=settings.analysis.session_timeout_minutes * 60,
        )

        if result.returncode == 0:
            state.python_result = result.stdout.strip()
            state.add_message("assistant", f"Python executed successfully")
            logger.info("Python execution completed successfully")
        else:
            state.python_error = result.stderr.strip()
            state.retry_count += 1
            logger.error(f"Python execution error: {state.python_error}")

            if state.retry_count < settings.analysis.max_sql_retries:
                state.add_message("system", f"Python failed (attempt {state.retry_count}), will retry")

        duration = time.time() - start_time
        state.update_timing("python_execute", duration)

        return {
            "python_result": state.python_result,
            "python_error": state.python_error,
            "retry_count": state.retry_count,
        }

    except subprocess.TimeoutExpired:
        error_msg = f"Python execution timed out after {settings.analysis.session_timeout_minutes} minutes"
        logger.error(error_msg)
        state.python_error = error_msg
        return {"python_error": state.python_error}

    except Exception as e:
        logger.error(f"Error in python_execute_node: {e}")
        state.python_error = str(e)
        state.add_message("system", f"Python execution failed: {str(e)}")
        return {"python_error": state.python_error}
