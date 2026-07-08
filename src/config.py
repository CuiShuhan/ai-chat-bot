import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    openai_api_key: str
    openai_model: str
    openai_tts_model: str
    openai_tts_voice: str
    openai_whisper_model: str
    twilio_account_sid: str
    twilio_auth_token: str
    twilio_phone_number: str
    target_phone_number: str
    public_url: str
    server_host: str
    server_port: int
    max_call_duration: int
    max_turns: int
    silence_threshold_ms: int
    min_speech_ms: int
    scenarios_dir: Path
    artifacts_dir: Path
    recordings_dir: Path
    transcripts_dir: Path


def get_settings() -> Settings:
    return Settings(
        openai_api_key=os.environ.get("OPENAI_API_KEY", ""),
        openai_model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
        openai_tts_model=os.environ.get("OPENAI_TTS_MODEL", "tts-1"),
        openai_tts_voice=os.environ.get("OPENAI_TTS_VOICE", "nova"),
        openai_whisper_model=os.environ.get("OPENAI_WHISPER_MODEL", "whisper-1"),
        twilio_account_sid=os.environ.get("TWILIO_ACCOUNT_SID", ""),
        twilio_auth_token=os.environ.get("TWILIO_AUTH_TOKEN", ""),
        twilio_phone_number=os.environ.get("TWILIO_PHONE_NUMBER", ""),
        target_phone_number=os.environ.get(
            "TARGET_PHONE_NUMBER", "+18054398008"
        ),
        public_url=os.environ.get("PUBLIC_URL", "").rstrip("/"),
        server_host=os.environ.get("SERVER_HOST", "0.0.0.0"),
        server_port=int(os.environ.get("SERVER_PORT", "8000")),
        max_call_duration=int(os.environ.get("MAX_CALL_DURATION", "180")),
        max_turns=int(os.environ.get("MAX_TURNS", "20")),
        silence_threshold_ms=int(os.environ.get("SILENCE_THRESHOLD_MS", "1200")),
        min_speech_ms=int(os.environ.get("MIN_SPEECH_MS", "400")),
        scenarios_dir=ROOT_DIR / "scenarios",
        artifacts_dir=ROOT_DIR / "artifacts",
        recordings_dir=ROOT_DIR / "artifacts" / "recordings",
        transcripts_dir=ROOT_DIR / "artifacts" / "transcripts",
    )


def validate_runtime_settings(settings: Settings) -> None:
    missing = []
    if not settings.openai_api_key:
        missing.append("OPENAI_API_KEY")
    if not settings.twilio_account_sid:
        missing.append("TWILIO_ACCOUNT_SID")
    if not settings.twilio_auth_token:
        missing.append("TWILIO_AUTH_TOKEN")
    if not settings.twilio_phone_number:
        missing.append("TWILIO_PHONE_NUMBER")
    if not settings.public_url:
        missing.append("PUBLIC_URL")
    if missing:
        raise ValueError(
            "Missing required environment variables: " + ", ".join(missing)
        )
