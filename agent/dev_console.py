"""Local console runner — talk to the agent through your mic & speakers.

This is the free, no-telephony way to trial the agent. It runs the exact same
brain as a real call (Deepgram STT -> LLM -> ElevenLabs TTS, contextual turn
detector + Silero VAD, the qualification persona, and the function tools) but
against your computer's audio instead of a phone over SIP. No Twilio, no Supabase
required.

Run:
    python dev_console.py console

Then just start talking. At the end it prints the strict-JSON lead score so you
can see the scoring pass too.
"""

from __future__ import annotations

import json
import logging

from dotenv import load_dotenv
from livekit.agents import AgentSession, JobContext, WorkerOptions, cli
from livekit.plugins import deepgram, silero
from livekit.plugins.turn_detector.multilingual import MultilingualModel

# Reuse the real agent definition, persona, tools, and helpers.
from agent import (
    QualificationAgent,
    UserData,
    _build_transcript,
    _opening_line,
    _wire_observability,
)
from config import get_settings
from db import LeadStore
from dispatch_metadata import LeadDialInfo
from prompts import system_prompt
from providers import build_llm, build_tts
from scoring import score_lead

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("dev_console")


async def entrypoint(ctx: JobContext) -> None:
    s = get_settings()

    # A placeholder "lead" — no real phone, no DB id. DB writes short-circuit on
    # the empty lead_id, so nothing is persisted in console mode.
    dial = LeadDialInfo(lead_id="", phone="console", name="there")
    userdata = UserData(dial=dial, store=LeadStore())

    agent = QualificationAgent(
        instructions=system_prompt(
            agent_name=s.agent_display_name,
            brokerage=s.brokerage_name,
            lead_name=None,
        )
    )

    session: AgentSession[UserData] = AgentSession(
        userdata=userdata,
        stt=deepgram.STT(model=s.deepgram_model, language=s.deepgram_language),
        llm=build_llm(),
        tts=build_tts(),
        vad=silero.VAD.load(),
        turn_detection=MultilingualModel(),
        min_interruption_duration=0.5,
        min_endpointing_delay=0.6,
        max_endpointing_delay=5.0,
        allow_interruptions=True,
    )

    _wire_observability(session, userdata)

    # On exit, run the same scoring pass and print the strict JSON to the console.
    async def show_score() -> None:
        transcript = _build_transcript(session)
        if not transcript.strip():
            return
        print("\n" + "=" * 60)
        print(" FINAL LEAD SCORE (strict JSON)")
        print("=" * 60)
        scored = await score_lead(transcript, userdata.captured)
        scored["transcript"] = transcript
        print(json.dumps(scored, indent=2))
        print("=" * 60)
        await userdata.store.aclose()

    ctx.add_shutdown_callback(show_score)

    await ctx.connect()
    await session.start(agent=agent, room=ctx.room)

    # Greet immediately, just like on a real call.
    await session.say(
        _opening_line(s.agent_display_name, s.brokerage_name, None),
        allow_interruptions=True,
    )


if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))
