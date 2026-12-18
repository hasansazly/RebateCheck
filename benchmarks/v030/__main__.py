import json
import sys
from .study import replay

if len(sys.argv) != 1:
    raise SystemExit("Replay takes no arguments")
result = replay()
print(json.dumps(result,indent=2))
raise SystemExit(0 if result["passed"] else 1)
