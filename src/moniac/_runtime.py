"""Where moniac runs: an ordinary Python, or a browser kernel (Pyodide, JupyterLite).

A browser kernel has no sockets and no threads, so the features that need them (the
data connectors, the studio server, the LLM helpers) raise a
:class:`~moniac.MoniacError` that names what to use instead.
"""

from __future__ import annotations

import sys


def in_browser() -> bool:
    """True in a kernel that runs in the browser (``sys.platform == "emscripten"``)."""
    return sys.platform == "emscripten"
