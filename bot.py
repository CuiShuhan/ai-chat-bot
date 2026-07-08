#!/usr/bin/env python3
from __future__ import annotations

import argparse
import logging
import sys

from src.runner import run_scenario

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("bot")


def main() -> int:
    parser = argparse.ArgumentParser(description="PGAI orthopedic voice test bot")
    parser.add_argument(
        "--scenario",
        type=int,
        required=True,
        help="Scenario number (1-10)",
    )
    parser.add_argument(
        "--no-server",
        action="store_true",
        help="Assume the FastAPI server is already running",
    )
    args = parser.parse_args()

    if args.scenario < 1 or args.scenario > 10:
        logger.error("Scenario must be between 1 and 10")
        return 1

    try:
        run_scenario(args.scenario, start_server=not args.no_server)
    except Exception as exc:
        logger.exception("Call failed: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
