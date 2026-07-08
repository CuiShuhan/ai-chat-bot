#!/usr/bin/env python3
"""Validate project setup without placing phone calls."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import get_settings, validate_runtime_settings
from src.scenario import list_scenarios, load_scenario
from src.telephony.audio_pipeline import AudioPipeline


def main() -> int:
    settings = get_settings()
    scenarios = list_scenarios()
    print(f"Scenarios found: {len(scenarios)}")

    for num in scenarios:
        scenario = load_scenario(num)
        print(f"  - {scenario.id}: {scenario.chief_complaint}")

    pipeline = AudioPipeline(settings)
    pcm = b"\x00\x10" * 400
    wav = pipeline.pcm_to_wav(pcm)
    assert wav.startswith(b"RIFF")
    chunks = pipeline.chunk_for_twilio(pcm)
    assert chunks
    print("Audio pipeline: OK")

    if not shutil.which("ffmpeg"):
        print("WARNING: ffmpeg not found on PATH (required for MP3 export)")
    else:
        print("ffmpeg: OK")

    try:
        validate_runtime_settings(settings)
        print("Environment variables: OK")
    except ValueError as exc:
        print(f"Environment variables: MISSING ({exc})")
        print("Fill in .env before running bot.py")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
