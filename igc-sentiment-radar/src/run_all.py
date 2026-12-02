"""Run the whole pipeline in order. Pass --api to label and debate through the Anthropic API
(needs ANTHROPIC_API_KEY); otherwise the versioned Claude Code labels/texts are used."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent
STEPS = ["build_dataset.py", "clean.py", "teacher.py", "hf_models.py", "analysis.py",
         "narratives.py", "early_warning.py", "daily_digest.py", "release_impact.py", "official_update.py", "november.py", "agents.py", "report.py"]
API_STEPS = {"teacher.py", "agents.py"}


def main() -> int:
    use_api = "--api" in sys.argv
    for step in STEPS:
        cmd = [sys.executable, str(SRC / step)] + (["--api"] if use_api and step in API_STEPS else [])
        print(f"== {step}", flush=True)
        if subprocess.run(cmd, cwd=SRC).returncode != 0:
            print(f"failed at {step}")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
