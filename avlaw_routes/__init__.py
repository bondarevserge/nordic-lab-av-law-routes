"""Compatibility alias: `avlaw_routes` is the earlier name of `nb_law_routes`.

Importing `avlaw_routes.X` returns the same module object as `nb_law_routes.X`.
"""

import importlib
import pkgutil
import sys

import nb_law_routes as _pkg
from nb_law_routes import *  # noqa: F401,F403
from nb_law_routes import __all__, __version__  # noqa: F401

for _info in pkgutil.walk_packages(_pkg.__path__, _pkg.__name__ + "."):
    if _info.name.endswith(".__main__"):
        continue
    _mod = importlib.import_module(_info.name)
    sys.modules["avlaw_routes" + _info.name[len("nb_law_routes"):]] = _mod
    _rest = _info.name[len("nb_law_routes."):]
    if "." not in _rest:
        globals()[_rest] = _mod
