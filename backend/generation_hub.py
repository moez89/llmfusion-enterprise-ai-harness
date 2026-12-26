"""In-process pub/sub for in-flight council generations.

The council run is executed in a background asyncio task that outlives the HTTP
request (so closing the tab does not cancel it). This hub lets one or more SSE
clients subscribe to a run's events: a late subscriber first replays the events
buffered so far, then receives live events until the run finishes.

Single-instance only by design (matches the chosen "survive tab close, not
server restart" resilience tier). State lives in process memory and is dropped
shortly after a run completes.
"""

import asyncio
from typing import Any, Dict, List, Optional, Set, Tuple


class _Run:
    def __init__(self) -> None:
        self.buffer: List[Dict[str, Any]] = []
        self.subscribers: Set[asyncio.Queue] = set()
        self.done: bool = False


_runs: Dict[str, _Run] = {}
# Keep a finished run's buffer briefly so a just-too-late reconnect can still
# replay the terminal events before falling back to a DB reload.
_RETAIN_AFTER_DONE_SECONDS = 30


def start(message_id: str) -> None:
    _runs[message_id] = _Run()


def is_active(message_id: str) -> bool:
    return message_id in _runs


def publish(message_id: str, event: Dict[str, Any]) -> None:
    run = _runs.get(message_id)
    if run is None:
        return
    run.buffer.append(event)
    for q in list(run.subscribers):
        q.put_nowait(event)


def finish(message_id: str) -> None:
    run = _runs.get(message_id)
    if run is None:
        return
    run.done = True
    # Wake subscribers with the sentinel so their loops can exit.
    for q in list(run.subscribers):
        q.put_nowait(None)
    try:
        asyncio.get_running_loop().call_later(
            _RETAIN_AFTER_DONE_SECONDS, _runs.pop, message_id, None
        )
    except RuntimeError:
        _runs.pop(message_id, None)


def attach(message_id: str) -> Optional[Tuple[List[Dict[str, Any]], "asyncio.Queue", bool]]:
    """Register a subscriber. Returns (replay_buffer, queue, already_done) or
    None if the run is unknown (already evicted — caller should reload from DB).

    Snapshotting the buffer and registering the queue happen with no await in
    between, so under asyncio's single-threaded model it is atomic: no event is
    missed or duplicated across the replay/live boundary.
    """
    run = _runs.get(message_id)
    if run is None:
        return None
    q: asyncio.Queue = asyncio.Queue()
    replay = list(run.buffer)
    run.subscribers.add(q)
    return replay, q, run.done


def detach(message_id: str, q: "asyncio.Queue") -> None:
    run = _runs.get(message_id)
    if run is not None:
        run.subscribers.discard(q)
