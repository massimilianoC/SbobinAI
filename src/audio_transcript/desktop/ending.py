"""End a desktop process after its window has closed."""

from __future__ import annotations

import os
import sys
import threading
import time

GRACE_SECONDS = 2.0


def end_process(code: int, grace: float = GRACE_SECONDS) -> int:
    """Return ``code`` when nothing holds the process; otherwise leave after ``grace`` seconds.

    pywebview answers each page call on an ordinary thread that hands the result to the page
    and waits for ever when the page closed in the meantime. Python waits for such threads at
    exit, so the process, and its Dock icon, would stay. Call this only after our own cleanup
    (worker, model server, settings) has finished. The local page server of pywebview runs on
    a daemon thread and ends with the process.
    """
    deadline = time.monotonic() + grace
    for thread in threading.enumerate():
        if thread is not threading.current_thread() and not thread.daemon:
            thread.join(max(0.0, deadline - time.monotonic()))
            if thread.is_alive():
                sys.stdout.flush()
                sys.stderr.flush()
                os._exit(code)
    return code
