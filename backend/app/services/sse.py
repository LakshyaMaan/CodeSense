import json
import asyncio
from typing import AsyncGenerator, Dict, Any, Optional

class SSEEvent:
    """Represents a structured Server-Sent Event compliant with standard browser EventSource."""
    def __init__(self, event: str, data: Dict[str, Any], id_: Optional[str] = None):
        self.event = event
        self.data = data
        self.id_ = id_

    def encode(self) -> str:
        lines = []
        if self.id_:
            lines.append(f"id: {self.id_}")
        lines.append(f"event: {self.event}")
        lines.append(f"data: {json.dumps(self.data)}")
        lines.append("\n")
        return "\n".join(lines)


async def sse_stream_generator(
    events: list[tuple[str, Dict[str, Any]]],
    delay_seconds: float = 0.05,
) -> AsyncGenerator[str, None]:
    """Generates an SSE stream emitting metadata, token, status, and completion events.
    Handles client disconnects and cancels cleanly.
    """
    try:
        # 1. Metadata Event
        yield SSEEvent("metadata", {"status": "STREAM_INITIALIZED", "version": "1.0.0"}).encode()
        await asyncio.sleep(delay_seconds)

        # 2. Token / Content Events
        for event_type, payload in events:
            yield SSEEvent(event_type, payload).encode()
            await asyncio.sleep(delay_seconds)

        # 3. Completion Event
        yield SSEEvent("complete", {"status": "STREAM_COMPLETED", "tokens_emitted": len(events)}).encode()

    except asyncio.CancelledError:
        # Clean resource cleanup upon client cancellation
        yield SSEEvent("error", {"detail": "Client disconnected from SSE stream."}).encode()
        raise
