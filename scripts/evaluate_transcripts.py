#!/usr/bin/env python3
"""Re-run bug evaluation on saved transcripts without placing new calls."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.agents.evaluator import EvaluatorAgent
from src.config import get_settings, validate_runtime_settings
from src.scenario import list_scenarios, load_scenario

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("evaluate_transcripts")


def main() -> int:
    settings = get_settings()
    validate_runtime_settings(settings)
    evaluator = EvaluatorAgent(settings)
    all_bugs: list[dict] = []

    for num in list_scenarios():
        scenario = load_scenario(num)
        transcript_path = settings.transcripts_dir / f"{scenario.id}.txt"
        if not transcript_path.exists():
            logger.warning("Skipping %s — no transcript at %s", scenario.id, transcript_path)
            continue
        transcript = transcript_path.read_text(encoding="utf-8")
        bugs = evaluator.evaluate(scenario, transcript)
        all_bugs.extend(bugs)
        logger.info("%s: %s bug(s) found", scenario.id, len(bugs))

    output = settings.artifacts_dir / "bug_report.md"
    evaluator.write_bug_report(all_bugs, output)
    logger.info("Wrote %s", output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
