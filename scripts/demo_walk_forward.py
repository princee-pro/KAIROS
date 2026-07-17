"""Verify the walk-forward framework on synthetic data without promoting a model."""

from __future__ import annotations

import json

from kairos.research.demo import build_demo_report, summarize_report


def main() -> None:
    summary = summarize_report(build_demo_report())
    print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
