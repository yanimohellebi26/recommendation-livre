"""Vercel entry point: the BookBot API as one Python function.

It needs ``VERTEX_API_KEY`` in the project's environment variables; without a key,
``/health`` reports no engine and recommendations answer 503.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from main import app  # noqa: E402

__all__ = ["app"]
