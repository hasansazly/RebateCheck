"""Recompute the deterministic checks. Never create a replacement seed."""
import json
from .study import replay

print(json.dumps(replay(), indent=2))
