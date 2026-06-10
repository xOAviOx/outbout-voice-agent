"""Central configuration for the voice agent worker.

Everything that should be swappable lives here: the LLM, the TTS engine, and
the provider keys. Telephony, STT, and the orchestration framework are fixed by
the project spec, but the LLM and TTS are deliberately behind a single switch so
you can trade quality for latency without touching the call logic.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()


def _env(name: str, default: str | None = None, *, required: bool = False) -> str:
    value = os.getenv(name, default)
    if required and not value:
        raise RuntimeError(
            f"Missing required environment variable: {name}. "
            f"Copy agent/.env.example to agent/.env and fill it in."
        )
    return value or ""


@dataclass(frozen=True)
class Settings:
    # --- LiveKit ---
    livekit_url: str = field(default_factory=lambda: _env("LIVEKIT_URL", required=True))
    livekit_api_key: str = field(default_factory=lambda: _env("LIVEKIT_API_KEY", required=True))
    livekit_api_secret: str = field(default_factory=lambda: _env("LIVEKIT_API_SECRET", required=True))
    sip_trunk_id: str = field(default_factory=lambda: _env("LIVEKIT_SIP_TRUNK_ID"))

    # The agent name MUST match what the dashboard dispatches to. See web/lib/livekit.ts.
    agent_name: str = field(default_factory=lambda: _env("AGENT_NAME", "outbound-caller"))

    # --- Provider keys ---
    deepgram_api_key: str = field(default_factory=lambda: _env("DEEPGRAM_API_KEY"))
    elevenlabs_api_key: str = field(default_factory=lambda: _env("ELEVENLABS_API_KEY"))
    google_api_key: str = field(default_factory=lambda: _env("GOOGLE_API_KEY"))
    openai_api_key: str = field(default_factory=lambda: _env("OPENAI_API_KEY"))
    cartesia_api_key: str = field(default_factory=lambda: _env("CARTESIA_API_KEY"))

    # --- Supabase ---
    # Optional: only needed to persist leads/transcripts. Console/dev runs work
    # without it (writes are skipped gracefully).
    supabase_url: str = field(default_factory=lambda: _env("SUPABASE_URL"))
    supabase_service_key: str = field(default_factory=lambda: _env("SUPABASE_SERVICE_KEY"))

    @property
    def supabase_enabled(self) -> bool:
        return bool(self.supabase_url and self.supabase_service_key
                    and not self.supabase_url.startswith("https://xxxx"))

    # --- Model selection (the "one config value" swaps) ---
    # LLM provider for conversational turns: "google" | "openai"
    llm_provider: str = field(default_factory=lambda: _env("LLM_PROVIDER", "google"))
    # Fast model used for live turns.
    llm_model: str = field(default_factory=lambda: _env("LLM_MODEL", "gemini-2.5-flash"))
    # Heavier model used once at the end for structured scoring.
    scoring_model: str = field(default_factory=lambda: _env("SCORING_MODEL", "gemini-2.5-flash"))

    # TTS engine: "elevenlabs" | "cartesia"
    tts_provider: str = field(default_factory=lambda: _env("TTS_PROVIDER", "elevenlabs"))
    elevenlabs_voice_id: str = field(default_factory=lambda: _env("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM"))
    elevenlabs_model: str = field(default_factory=lambda: _env("ELEVENLABS_MODEL", "eleven_flash_v2_5"))
    cartesia_voice_id: str = field(default_factory=lambda: _env("CARTESIA_VOICE_ID", "a0e99841-438c-4a64-b679-ae501e7d6091"))
    cartesia_model: str = field(default_factory=lambda: _env("CARTESIA_MODEL", "sonic-3"))

    # STT
    deepgram_model: str = field(default_factory=lambda: _env("DEEPGRAM_MODEL", "nova-3"))
    deepgram_language: str = field(default_factory=lambda: _env("DEEPGRAM_LANGUAGE", "en"))

    # --- Behaviour ---
    # Brokerage / caller identity injected into the prompt for compliance.
    brokerage_name: str = field(default_factory=lambda: _env("BROKERAGE_NAME", "Skyline Realty"))
    agent_display_name: str = field(default_factory=lambda: _env("AGENT_DISPLAY_NAME", "Riya"))
    # Seconds of silence after dialing before we treat the call as unanswered.
    answer_timeout_s: float = field(default_factory=lambda: float(_env("ANSWER_TIMEOUT_S", "45")))
    # Max call duration as a safety valve (seconds).
    max_call_duration_s: float = field(default_factory=lambda: float(_env("MAX_CALL_DURATION_S", "420")))


@lru_cache
def get_settings() -> Settings:
    return Settings()
