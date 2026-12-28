"""Child-process options shared by every adapter."""

from __future__ import annotations

import os
import subprocess


def hidden_process() -> dict:
    """Keep a console window from flashing when a windowed Windows app starts a tool."""
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}
