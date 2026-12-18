#!/usr/bin/env python3
"""Benchmark v2: Law-in-Force vs. Legal Fiction: 8 European Statutory Traps That Break Legal AI.

Offline and deterministic. Run from a checkout:

    python3 benchmarks/eval_routes.py --format markdown

The cases live in nb_law_routes/benchmark.py so the CLI, the MCP server and this script
report the same numbers.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nb_law_routes.benchmark import main, render_markdown, run_benchmark  # noqa: E402

__all__ = ["main", "render_markdown", "run_benchmark"]

if __name__ == "__main__":
    raise SystemExit(main())
