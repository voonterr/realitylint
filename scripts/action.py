from __future__ import annotations

import os
import sys
from pathlib import Path

ACTION_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ACTION_ROOT))

from realitylint.cli import main  # noqa: E402


def run() -> int:
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    return main(
        sys.argv[1:] + ["--github-annotations"],
        github_summary_path=Path(summary) if summary else None,
    )


if __name__ == "__main__":
    raise SystemExit(run())
