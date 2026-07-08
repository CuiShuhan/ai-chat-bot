from __future__ import annotations

import logging
import threading
import time

import httpx
import uvicorn

from src.config import get_settings, validate_runtime_settings
from src.scenario import load_scenario
from src.telephony.server import app, call_manager, completed_results

logger = logging.getLogger(__name__)


def start_server_background() -> threading.Thread:
    settings = get_settings()

    def _run() -> None:
        uvicorn.run(
            app,
            host=settings.server_host,
            port=settings.server_port,
            log_level="info",
        )

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()
    return thread


def wait_for_health(timeout: float = 20.0) -> None:
    settings = get_settings()
    deadline = time.time() + timeout
    url = f"http://127.0.0.1:{settings.server_port}/health"
    while time.time() < deadline:
        try:
            response = httpx.get(url, timeout=1.0)
            if response.status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.5)
    raise RuntimeError("Server did not become healthy in time")


def wait_for_call_result(call_key: str, timeout: float = 240.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        result = completed_results.get(call_key)
        if result:
            return result
        time.sleep(1.0)
    raise TimeoutError(f"Call {call_key} did not complete within {timeout}s")


def run_scenario(scenario_num: int, start_server: bool) -> dict:
    settings = get_settings()
    validate_runtime_settings(settings)

    if start_server:
        start_server_background()
        wait_for_health()

    scenario = load_scenario(scenario_num)
    call_info = call_manager.place_call(scenario_num)
    logger.info(
        "Scenario %s (%s) call placed: %s",
        scenario_num,
        scenario.id,
        call_info["call_sid"],
    )

    result = wait_for_call_result(call_info["call_key"])
    logger.info(
        "Call complete. Transcript: %s Recording: %s",
        result["paths"]["transcript"],
        result["paths"]["recording"],
    )
    if result["bugs"]:
        logger.info("Found %s potential bug(s)", len(result["bugs"]))
    return result
