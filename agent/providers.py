"""LLM and TTS factories.

These are the project's deliberate swap points:
  * LLM_PROVIDER / LLM_MODEL  -> Gemini 2.5 Flash (default) or a GPT-5-class model.
  * TTS_PROVIDER              -> ElevenLabs Flash v2.5 (default) or Cartesia Sonic-3.

STT (Deepgram Nova-3) and the orchestration framework are fixed by the spec, so
they're wired inline in agent.py rather than here.
"""

from __future__ import annotations

import logging

from livekit.agents.llm import LLM
from livekit.agents.tts import TTS
from livekit.plugins import cartesia, elevenlabs, google, openai

from config import get_settings

logger = logging.getLogger("agent.providers")


def build_llm() -> LLM:
    s = get_settings()
    if s.llm_provider == "openai":
        logger.info("LLM: openai %s", s.llm_model)
        return openai.LLM(model=s.llm_model, temperature=0.6)
    logger.info("LLM: google %s", s.llm_model)
    # google.LLM reads GOOGLE_API_KEY from the environment.
    return google.LLM(model=s.llm_model, temperature=0.6)


def build_tts() -> TTS:
    s = get_settings()
    if s.tts_provider == "cartesia":
        logger.info("TTS: cartesia %s", s.cartesia_model)
        return cartesia.TTS(model=s.cartesia_model, voice=s.cartesia_voice_id)
    logger.info("TTS: elevenlabs %s", s.elevenlabs_model)
    return elevenlabs.TTS(voice_id=s.elevenlabs_voice_id, model=s.elevenlabs_model)
