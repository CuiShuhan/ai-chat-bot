from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from typing import Any

from twilio.rest import Client

from src.config import Settings

logger = logging.getLogger(__name__)


class CallManager:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = Client(settings.twilio_account_sid, settings.twilio_auth_token)
        self._pending: dict[str, dict[str, Any]] = {}

    def register_call(self, scenario_num: int) -> str:
        call_key = str(uuid.uuid4())
        self._pending[call_key] = {
            "scenario_num": scenario_num,
            "created_at": time.time(),
        }
        return call_key

    def pop_call_context(self, call_key: str) -> dict[str, Any] | None:
        return self._pending.pop(call_key, None)

    def get_voice_url(self, call_key: str) -> str:
        return f"{self._settings.public_url}/voice?call_key={call_key}"

    def get_status_url(self, call_key: str) -> str:
        return f"{self._settings.public_url}/status?call_key={call_key}"

    def place_call(self, scenario_num: int) -> dict[str, str]:
        call_key = self.register_call(scenario_num)
        call = self._client.calls.create(
            to=self._settings.target_phone_number,
            from_=self._settings.twilio_phone_number,
            url=self.get_voice_url(call_key),
            status_callback=self.get_status_url(call_key),
            status_callback_event=["completed", "failed", "busy", "no-answer"],
            record=True,
            recording_channels="dual",
            timeout=60,
        )
        logger.info("Placed call %s for scenario %s", call.sid, scenario_num)
        return {"call_sid": call.sid, "call_key": call_key}

    async def wait_for_completion(self, call_key: str, timeout: float = 240.0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if call_key not in self._pending:
                return True
            await asyncio.sleep(1.0)
        return False
