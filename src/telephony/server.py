from __future__ import annotations

import asyncio
import base64
import json
import logging
import time
from typing import Any

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import Response

from src.agents.evaluator import EvaluatorAgent
from src.agents.patient import PatientAgent
from src.config import Settings, get_settings
from src.scenario import load_scenario
from src.storage.artifacts import ArtifactStore, CallArtifacts
from src.telephony.audio_pipeline import AudioPipeline
from src.telephony.call_manager import CallManager

logger = logging.getLogger(__name__)

app = FastAPI(title="PGAI Voice Test Bot")
settings = get_settings()
call_manager = CallManager(settings)
artifact_store = ArtifactStore(settings)

# Shared state for active calls
active_calls: dict[str, dict[str, Any]] = {}
completed_results: dict[str, dict[str, Any]] = {}

_patient_agent: PatientAgent | None = None
_evaluator_agent: EvaluatorAgent | None = None


def get_patient_agent() -> PatientAgent:
    global _patient_agent
    if _patient_agent is None:
        _patient_agent = PatientAgent(settings)
    return _patient_agent


def get_evaluator_agent() -> EvaluatorAgent:
    global _evaluator_agent
    if _evaluator_agent is None:
        _evaluator_agent = EvaluatorAgent(settings)
    return _evaluator_agent


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/voice")
async def voice_webhook(request: Request) -> Response:
    call_key = request.query_params.get("call_key", "")
    stream_url = settings.public_url.replace("https://", "wss://").replace(
        "http://", "ws://"
    )
    twiml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
  <Connect>
    <Stream url="{stream_url}/media-stream">
      <Parameter name="call_key" value="{call_key}" />
    </Stream>
  </Connect>
</Response>"""
    return Response(content=twiml, media_type="application/xml")


@app.post("/status")
async def status_webhook(request: Request) -> dict[str, str]:
    form = await request.form()
    call_key = request.query_params.get("call_key", "")
    call_status = form.get("CallStatus", "")
    logger.info("Call %s status: %s", call_key, call_status)
    return {"ok": "true"}


@app.websocket("/media-stream")
async def media_stream(websocket: WebSocket) -> None:
    await websocket.accept()
    pipeline = AudioPipeline(settings)
    stream_sid: str | None = None
    call_key: str | None = None
    scenario_num: int | None = None
    scenario = None
    artifacts: CallArtifacts | None = None
    history: list[tuple[str, str]] = []
    turn_count = 0
    opening_sent = False
    call_started = time.monotonic()
    processing_lock = asyncio.Lock()

    try:
        while True:
            message = await websocket.receive_text()
            data = json.loads(message)
            event = data.get("event")

            if event == "start":
                stream_sid = data["start"]["streamSid"]
                custom = data["start"].get("customParameters", {})
                call_key = custom.get("call_key")
                context = call_manager.pop_call_context(call_key or "")
                if not context:
                    logger.error("Missing call context for key %s", call_key)
                    break
                scenario_num = context["scenario_num"]
                scenario = load_scenario(scenario_num)
                artifacts = CallArtifacts(
                    call_id=scenario.call_id,
                    scenario_id=scenario.id,
                )
                active_calls[call_key or ""] = {
                    "artifacts": artifacts,
                    "scenario": scenario,
                }
                opening_line = get_patient_agent().respond(
                    scenario, history, opening_already_sent=False
                )
                await _speak_patient_turn(
                    websocket=websocket,
                    stream_sid=stream_sid,
                    pipeline=pipeline,
                    text=opening_line,
                    artifacts=artifacts,
                )
                opening_sent = True
                artifacts.add_turn("patient", opening_line)
                history.append(("patient", opening_line))
                turn_count += 1

            elif event == "media" and artifacts and stream_sid:
                payload = base64.b64decode(data["media"]["payload"])
                pcm = pipeline.decode_mulaw(payload)
                artifacts.add_inbound_audio(pcm)

                utterance = pipeline.ingest_frame(payload)
                if utterance and turn_count < settings.max_turns:
                    async with processing_lock:
                        agent_text = await asyncio.to_thread(pipeline.transcribe, utterance)
                        if not agent_text:
                            continue
                        artifacts.add_turn("agent", agent_text)
                        history.append(("agent", agent_text))

                        patient_reply = await asyncio.to_thread(
                            get_patient_agent().respond,
                            scenario,
                            history,
                            opening_already_sent=True,
                        )
                        artifacts.add_turn("patient", patient_reply)
                        history.append(("patient", patient_reply))
                        turn_count += 1

                        await _speak_patient_turn(
                            websocket=websocket,
                            stream_sid=stream_sid,
                            pipeline=pipeline,
                            text=patient_reply,
                            artifacts=artifacts,
                        )

            elif event == "stop":
                break

            if artifacts and (time.monotonic() - call_started) > settings.max_call_duration:
                logger.info("Max call duration reached for %s", artifacts.call_id)
                break

    except WebSocketDisconnect:
        logger.info("WebSocket disconnected")
    finally:
        if artifacts and scenario and call_key:
            paths = artifact_store.save_call(artifacts)
            bugs = await asyncio.to_thread(
                get_evaluator_agent().evaluate,
                scenario,
                artifacts.format_transcript(),
            )
            completed_results[call_key] = {
                "paths": paths,
                "bugs": bugs,
                "scenario": scenario,
            }
            active_calls.pop(call_key, None)
            try:
                await websocket.close()
            except Exception:
                pass


async def _speak_patient_turn(
    websocket: WebSocket,
    stream_sid: str,
    pipeline: AudioPipeline,
    text: str,
    artifacts: CallArtifacts,
) -> None:
    pipeline.set_speaking(True)
    try:
        pcm = await asyncio.to_thread(pipeline.synthesize, text)
        artifacts.add_outbound_audio(pcm)
        chunks = pipeline.chunk_for_twilio(pcm)
        for chunk in chunks:
            payload = {
                "event": "media",
                "streamSid": stream_sid,
                "media": {"payload": chunk},
            }
            await websocket.send_text(json.dumps(payload))
            await asyncio.sleep(0.018)
    finally:
        pipeline.set_speaking(False)
        pipeline.reset_vad()
