"""One Linux high-water measurement, no fixture generation in this process."""
import gc
import hashlib
import json
from pathlib import Path
import sys
from .engines import NAMES, engine


def digest(keys):
    return hashlib.sha256(json.dumps(sorted(keys), separators=(",", ":")).encode()).hexdigest()


def kib(field):
    lines = Path("/proc/self/status").read_text().splitlines()
    return next(int(x.split()[1]) for x in lines if x.startswith(field + ":"))


def measure(method, folder):
    call = engine(method)
    def load(side):
        return {t:(folder / (side + t)).read_bytes() for t in NAMES}
    ma, mb = json.loads((folder / "maps").read_text())
    args = load("a"), ma, load("b"), mb
    gc.collect()
    Path("/proc/self/clear_refs").write_text("5\n")
    base = kib("VmRSS")
    result = call(*args)
    peak = kib("VmHWM")
    return dict(base=base, peak=peak, increase=max(0,peak-base), digest=digest(result))


if __name__ == "__main__":
    print(json.dumps(measure(sys.argv[1], Path(sys.argv[2]))))
