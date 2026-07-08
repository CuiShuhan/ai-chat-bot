from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from pydub import AudioSegment

from src.config import Settings


@dataclass
class TranscriptEntry:
    role: str
    text: str
    elapsed_s: float


@dataclass
class CallArtifacts:
    call_id: str
    scenario_id: str
    started_at: datetime = field(default_factory=datetime.utcnow)
    entries: list[TranscriptEntry] = field(default_factory=list)
    inbound_chunks: list[bytes] = field(default_factory=list)
    outbound_chunks: list[bytes] = field(default_factory=list)
    _start_monotonic: float = field(default_factory=time.monotonic)

    def add_turn(self, role: str, text: str) -> None:
        elapsed = time.monotonic() - self._start_monotonic
        self.entries.append(TranscriptEntry(role=role, text=text, elapsed_s=elapsed))

    def add_inbound_audio(self, pcm_bytes: bytes) -> None:
        self.inbound_chunks.append(pcm_bytes)

    def add_outbound_audio(self, pcm_bytes: bytes) -> None:
        self.outbound_chunks.append(pcm_bytes)

    def format_transcript(self) -> str:
        lines = [f"# Transcript: {self.call_id}", ""]
        for entry in self.entries:
            stamp = self._format_timestamp(entry.elapsed_s)
            label = "Patient" if entry.role == "patient" else "Agent"
            lines.append(f"[{stamp}] [{label}] {entry.text}")
        return "\n".join(lines) + "\n"

    @staticmethod
    def _format_timestamp(seconds: float) -> str:
        minutes = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{minutes}:{secs:02d}"


class ArtifactStore:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._settings.recordings_dir.mkdir(parents=True, exist_ok=True)
        self._settings.transcripts_dir.mkdir(parents=True, exist_ok=True)

    def save_call(self, artifacts: CallArtifacts) -> dict[str, Path]:
        transcript_path = self._settings.transcripts_dir / f"{artifacts.call_id}.txt"
        recording_path = self._settings.recordings_dir / f"{artifacts.call_id}.mp3"
        metadata_path = self._settings.artifacts_dir / f"{artifacts.call_id}.json"

        transcript_path.write_text(
            artifacts.format_transcript(), encoding="utf-8"
        )

        mixed = self._mix_audio(artifacts.inbound_chunks, artifacts.outbound_chunks)
        mixed.export(recording_path, format="mp3")

        metadata = {
            "call_id": artifacts.call_id,
            "scenario_id": artifacts.scenario_id,
            "started_at": artifacts.started_at.isoformat(),
            "turns": len(artifacts.entries),
            "transcript_path": str(transcript_path),
            "recording_path": str(recording_path),
        }
        metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

        return {
            "transcript": transcript_path,
            "recording": recording_path,
            "metadata": metadata_path,
        }

    def _mix_audio(
        self, inbound_chunks: list[bytes], outbound_chunks: list[bytes]
    ) -> AudioSegment:
        inbound = self._pcm_to_segment(b"".join(inbound_chunks))
        outbound = self._pcm_to_segment(b"".join(outbound_chunks))

        if len(inbound) == 0 and len(outbound) == 0:
            return AudioSegment.silent(duration=1000)

        max_len = max(len(inbound), len(outbound))
        if len(inbound) < max_len:
            inbound += AudioSegment.silent(duration=max_len - len(inbound))
        if len(outbound) < max_len:
            outbound += AudioSegment.silent(duration=max_len - len(outbound))

        return inbound.overlay(outbound)

    @staticmethod
    def _pcm_to_segment(pcm_bytes: bytes) -> AudioSegment:
        if not pcm_bytes:
            return AudioSegment.silent(duration=0)
        return AudioSegment(
            data=pcm_bytes,
            sample_width=2,
            frame_rate=8000,
            channels=1,
        )
