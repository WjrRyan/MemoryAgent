"""SSE streaming helper for analysis workflow progress."""

import asyncio
import json
import logging
from datetime import datetime
from typing import AsyncGenerator, Dict, Any

from fastapi import Request

logger = logging.getLogger(__name__)


async def stream_analysis_progress(
    analysis_id: str,
    request: Request,
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Stream analysis workflow progress via Server-Sent Events.

    Yields progress updates as the analysis workflow executes.
    """
    try:
        # Send initial event
        yield {
            "event": "progress",
            "data": {
                "analysis_id": analysis_id,
                "status": "started",
                "timestamp": datetime.utcnow().isoformat(),
            },
        }

        # Simulate workflow steps (in real implementation, this would
        # connect to the actual workflow execution)
        steps = [
            ("memory_injection", "Loading user context and memories"),
            ("planning", "Generating analysis plan"),
            ("sql_generation", "Generating SQL query"),
            ("sql_execution", "Executing SQL query"),
            ("python_generation", "Generating Python analysis"),
            ("python_execution", "Executing Python code"),
            ("report_generation", "Generating final report"),
            ("memory_update", "Updating memory and profile"),
        ]

        for step, description in steps:
            # Check if client disconnected
            if await request.is_disconnected():
                logger.info(f"Client disconnected during {step}")
                break

            # Send progress update
            yield {
                "event": "progress",
                "data": {
                    "analysis_id": analysis_id,
                    "step": step,
                    "description": description,
                    "status": "running",
                    "timestamp": datetime.utcnow().isoformat(),
                },
            }

            # Simulate step execution time
            await asyncio.sleep(0.5)

        # Send completion event
        yield {
            "event": "complete",
            "data": {
                "analysis_id": analysis_id,
                "status": "completed",
                "timestamp": datetime.utcnow().isoformat(),
            },
        }

    except Exception as e:
        logger.error(f"Error streaming progress: {e}")
        yield {
            "event": "error",
            "data": {
                "analysis_id": analysis_id,
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat(),
            },
        }


async def sse_generator(
    progress_stream: AsyncGenerator[Dict[str, Any], None],
) -> AsyncGenerator[str, None]:
    """
    Convert progress events to SSE format.

    Formats events as SSE: "event: <type>\ndata: <json>\n\n"
    """
    async for event in progress_stream:
        event_type = event.get("event", "message")
        data = event.get("data", {})

        # Format as SSE
        sse_message = f"event: {event_type}\ndata: {json.dumps(data)}\n\n"
        yield sse_message
