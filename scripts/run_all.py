#!/usr/bin/env python3
from __future__ import annotations

import logging
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.agents.evaluator import EvaluatorAgent
from src.config import get_settings, validate_runtime_settings
from src.runner import run_scenario, start_server_background, wait_for_health
from src.scenario import list_scenarios

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("run_all")


def main() -> int:
    settings = get_settings()
    validate_runtime_settings(settings)

    start_server_background()
    wait_for_health()

    scenarios = list_scenarios()
    if not scenarios:
        logger.error("No scenarios found in %s", settings.scenarios_dir)
        return 1

    all_bugs: list[dict] = []
    for scenario_num in scenarios:
        logger.info("=== Running scenario %s ===", scenario_num)
        try:
            result = run_scenario(scenario_num, start_server=False)
            all_bugs.extend(result.get("bugs", []))
        except Exception as exc:
            logger.exception("Scenario %s failed: %s", scenario_num, exc)
        time.sleep(30)

    evaluator = EvaluatorAgent(settings)
    bug_report_path = settings.artifacts_dir / "bug_report.md"
    evaluator.write_bug_report(all_bugs, bug_report_path)
    logger.info("Bug report written to %s", bug_report_path)
    logger.info("Completed %s scenarios", len(scenarios))
    return 0


if __name__ == "__main__":
    sys.exit(main())
