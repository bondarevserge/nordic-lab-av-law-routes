"""Nordic-Baltic Law Routes: reproducible checks of official sources for audiovisual law.

Independent open-source software. Not legal advice. Not an assessment of transposition.
"""

from . import countries
from .rules import RouteError, compare, evaluate, load_route, validate

__version__ = "0.3.0"
__all__ = ["RouteError", "compare", "countries", "evaluate", "load_route", "validate"]
