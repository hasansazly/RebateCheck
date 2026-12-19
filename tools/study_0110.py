"""Run the independent Prompt 28 qualification with the unchanged v090 methods."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from benchmarks.v090 import __main__ as runner, study


def main():
    prior_sources = study.sources
    study.DATA = study.ROOT / "benchmarks/v090/evidence_0110"
    def sources():
        paths = ("docs/STUDY_0110.md", "tools/study_0110.py", "tests/test_28_keys.py")
        return {**prior_sources(), **{p: study.fingerprint(study.ROOT / p) for p in paths}}
    study.sources = sources
    runner.main()


if __name__ == "__main__":
    main()
