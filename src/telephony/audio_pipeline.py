from __future__ import annotations

import audioop
import io
import struct
import time
from dataclasses import dataclass, field

from openai import OpenAI
from pydub import AudioSegment

from src.config import Settings


@dataclass
class VADState:
    speech_started: bool = False
    last_voice_at: float = field(default_factory=time.monotonic)
    buffer: bytearray = field(default_factory=bytearray)


class AudioPipeline:
    SAMPLE_RATE = 8000
    FRAME_MS = 20
    FRAME_BYTES = int(SAMPLE_RATE * 0.02)  # 20ms of 16-bit mono PCM

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: OpenAI | None = None
        self._vad = VADState()
        self._is_speaking = False

    def _get_client(self) -> OpenAI:
        if self._client is None:
            self._client = OpenAI(api_key=self._settings.openai_api_key)
        return self._client

    def set_speaking(self, speaking: bool) -> None:
        self._is_speaking = speaking
        if speaking:
            self.reset_vad()

    def reset_vad(self) -> None:
        self._vad = VADState()

    def decode_mulaw(self, payload: bytes) -> bytes:
        return audioop.ulaw2lin(payload, 2)

    def encode_mulaw(self, pcm: bytes) -> bytes:
        return audioop.lin2ulaw(pcm, 2)

    def ingest_frame(self, mulaw_payload: bytes) -> bytes | None:
        if self._is_speaking:
            return None

        pcm = self.decode_mulaw(mulaw_payload)
        rms = audioop.rms(pcm, 2)
        now = time.monotonic()

        if rms > 400:
            self._vad.speech_started = True
            self._vad.last_voice_at = now
            self._vad.buffer.extend(pcm)
        elif self._vad.speech_started:
            self._vad.buffer.extend(pcm)
            silence_ms = (now - self._vad.last_voice_at) * 1000
            speech_ms = len(self._vad.buffer) / (self.SAMPLE_RATE * 2) * 1000
            if (
                silence_ms >= self._settings.silence_threshold_ms
                and speech_ms >= self._settings.min_speech_ms
            ):
                utterance = bytes(self._vad.buffer)
                self.reset_vad()
                return utterance
        return None

    def pcm_to_wav(self, pcm: bytes) -> bytes:
        buffer = io.BytesIO()
        buffer.write(b"RIFF")
        buffer.write(struct.pack("<I", 36 + len(pcm)))
        buffer.write(b"WAVE")
        buffer.write(b"fmt ")
        buffer.write(
            struct.pack(
                "<IHHIIHH",
                16,
                1,
                1,
                self.SAMPLE_RATE,
                self.SAMPLE_RATE * 2,
                2,
                16,
            )
        )
        buffer.write(b"data")
        buffer.write(struct.pack("<I", len(pcm)))
        buffer.write(pcm)
        return buffer.getvalue()

    def transcribe(self, pcm: bytes) -> str:
        wav_bytes = self.pcm_to_wav(pcm)
        wav_file = io.BytesIO(wav_bytes)
        wav_file.name = "audio.wav"
        result = self._get_client().audio.transcriptions.create(
            model=self._settings.openai_whisper_model,
            file=wav_file,
            language="en",
        )
        return (result.text or "").strip()

    def synthesize(self, text: str) -> bytes:
        response = self._get_client().audio.speech.create(
            model=self._settings.openai_tts_model,
            voice=self._settings.openai_tts_voice,
            input=text,
            response_format="mp3",
        )
        mp3_bytes = response.read()
        segment = AudioSegment.from_file(io.BytesIO(mp3_bytes), format="mp3")
        segment = (
            segment.set_frame_rate(self.SAMPLE_RATE).set_channels(1).set_sample_width(2)
        )
        return segment.raw_data

    def chunk_for_twilio(self, pcm: bytes) -> list[str]:
        import base64

        chunks = []
        for i in range(0, len(pcm), self.FRAME_BYTES):
            frame = pcm[i : i + self.FRAME_BYTES]
            if len(frame) < self.FRAME_BYTES:
                frame += b"\x00" * (self.FRAME_BYTES - len(frame))
            chunks.append(base64.b64encode(self.encode_mulaw(frame)).decode("ascii"))
        return chunks
