"""Outbound real-estate lead-qualification voice agent (LiveKit Agents 1.x).

Flow
----
1. The dashboard creates an explicit agent dispatch into a fresh room, passing
   the lead (phone, name, lead_id) as JSON job metadata.
2. This worker picks up the dispatch, dials the lead over the Twilio SIP trunk
   via LiveKit SIP, and waits until the call is answered.
3. An `AgentSession` (Deepgram STT -> LLM -> ElevenLabs/Cartesia TTS, with the
   semantic turn detector + Silero VAD) runs the qualification conversation.
4. Function tools persist each captured field as it's learned, book callbacks,
   handle opt-outs and voicemail, and hang up gracefully.
5. On shutdown we run one final scoring pass (strict JSON) and upsert the result
   plus the full transcript to Supabase.

The realtime loop, interruption handling, VAD, and endpointing are all owned by
LiveKit — we do not touch raw mulaw/WebSocket audio.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import Any

from dotenv import load_dotenv
from livekit import api
from livekit.agents import (
    Agent,
    AgentSession,
    JobContext,
    JobProcess,
    RoomInputOptions,
    RunContext,
    WorkerOptions,
    cli,
    function_tool,
    get_job_context,
    metrics,
    MetricsCollectedEvent,
)
from livekit.plugins import deepgram, silero
from livekit.plugins.turn_detector.multilingual import MultilingualModel

from config import get_settings
from db import LeadStore
from dispatch_metadata import LeadDialInfo, parse_metadata
from prompts import VOICEMAIL_MESSAGE_TEMPLATE, system_prompt
from providers import build_llm, build_tts
from scoring import score_lead

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("agent")

# Fields the LLM is allowed to persist via save_qualification.
QUALIFICATION_FIELDS = {
    "intent",
    "property_type",
    "budget",
    "location",
    "timeline",
    "financing",
    "callback_time",
    "consent",
}

# Phrases that strongly suggest we reached an answering machine.
_VOICEMAIL_HINTS = (
    "leave a message",
    "after the tone",
    "after the beep",
    "is not available",
    "unavailable right now",
    "record your message",
    "voicemail",
    "please leave",
    "at the sound of the tone",
)


def _coerce_consent(value: Any) -> bool:
    return str(value).strip().lower() in {"true", "yes", "y", "1", "ok", "okay", "sure", "consent", "agreed"}


@dataclass
class UserData:
    """Per-call state shared between the agent, its tools, and finalization."""

    dial: LeadDialInfo
    store: LeadStore
    captured: dict[str, Any] = field(default_factory=dict)
    # completed | no_answer | voicemail | not_interested | failed
    outcome: str = "completed"
    not_interested_reason: str | None = None
    interruptions: int = 0
    finalized: bool = False


async def _hangup() -> None:
    """Delete the room, which disconnects everyone and ends the SIP call."""
    ctx = get_job_context()
    if ctx is None:
        return
    try:
        await ctx.api.room.delete_room(api.DeleteRoomRequest(room=ctx.room.name))
    except Exception as e:  # noqa: BLE001
        logger.warning("delete_room during hangup failed: %s", e)


class QualificationAgent(Agent):
    def __init__(self, *, instructions: str) -> None:
        super().__init__(instructions=instructions)

    # --- Function tools the LLM can call mid-call -------------------------

    @function_tool()
    async def save_qualification(self, ctx: RunContext[UserData], field: str, value: str) -> str:
        """Persist a single qualification field as soon as you learn it.

        Args:
            field: One of intent, property_type, budget, location, timeline,
                financing, callback_time, consent.
            value: The value the lead gave, in plain words.
        """
        field = field.strip().lower()
        if field not in QUALIFICATION_FIELDS:
            return f"Ignored unknown field '{field}'."

        data = ctx.userdata
        if field == "consent":
            stored: Any = _coerce_consent(value)
        else:
            stored = value
        data.captured[field] = stored

        await data.store.update_lead(data.dial.lead_id, {field: stored})
        logger.info("captured %s=%r (lead=%s)", field, stored, data.dial.lead_id)
        return f"Saved {field}."

    @function_tool()
    async def book_callback(self, ctx: RunContext[UserData], time_window: str) -> str:
        """Record the time window when a human sales agent should call back.

        Args:
            time_window: e.g. "tomorrow morning", "Saturday after 5pm".
        """
        data = ctx.userdata
        data.captured["callback_time"] = time_window
        await data.store.update_lead(data.dial.lead_id, {"callback_time": time_window})
        logger.info("callback booked: %s (lead=%s)", time_window, data.dial.lead_id)
        return f"Callback noted for {time_window}."

    @function_tool()
    async def flag_not_interested(self, ctx: RunContext[UserData], reason: str) -> str:
        """Mark the lead as not interested / opt-out / wrong number, then close.

        Call this the instant the person opts out, asks not to be called, or says
        it's a wrong number. Do not push back.

        Args:
            reason: Short reason, e.g. "not interested", "wrong number", "do not call".
        """
        data = ctx.userdata
        data.outcome = "not_interested"
        data.not_interested_reason = reason
        data.captured["consent"] = False
        await data.store.update_lead(
            data.dial.lead_id,
            {"consent": False, "qualified": False, "score": "cold"},
        )
        logger.info("flagged not interested: %s (lead=%s)", reason, data.dial.lead_id)
        return "Acknowledged. Close the call warmly now with end_call()."

    @function_tool()
    async def detected_voicemail(self, ctx: RunContext[UserData]) -> str:
        """Call this if you realize you are talking to a voicemail/answering machine."""
        await _go_to_voicemail(ctx.session, ctx.userdata)
        return "Voicemail handled."

    @function_tool()
    async def end_call(self, ctx: RunContext[UserData]) -> str:
        """Gracefully end the call after a brief sign-off."""
        # Let any in-flight goodbye finish playing before we drop the line.
        speech = ctx.session.current_speech
        if speech is not None:
            await speech.wait_for_playout()
        logger.info("end_call requested (lead=%s)", ctx.userdata.dial.lead_id)
        await _hangup()
        return "Call ended."


async def _go_to_voicemail(session: AgentSession, data: UserData) -> None:
    if data.outcome == "voicemail":
        return
    data.outcome = "voicemail"
    s = get_settings()
    msg = VOICEMAIL_MESSAGE_TEMPLATE.format(agent_name=s.agent_display_name, brokerage=s.brokerage_name)
    logger.info("leaving voicemail (lead=%s)", data.dial.lead_id)
    try:
        await session.say(msg, allow_interruptions=False)
    except Exception as e:  # noqa: BLE001
        logger.warning("voicemail say failed: %s", e)
    await _hangup()


def _build_transcript(session: AgentSession) -> str:
    lines: list[str] = []
    try:
        items = session.history.items
    except Exception:  # noqa: BLE001
        return ""
    for item in items:
        role = getattr(item, "role", None)
        if role not in ("user", "assistant"):
            continue
        text = getattr(item, "text_content", None)
        if not text:
            content = getattr(item, "content", None)
            if isinstance(content, list):
                text = " ".join(str(c) for c in content if isinstance(c, str))
            elif isinstance(content, str):
                text = content
        if not text:
            continue
        speaker = "Lead" if role == "user" else get_settings().agent_display_name
        lines.append(f"{speaker}: {text.strip()}")
    return "\n".join(lines)


def prewarm(proc: JobProcess) -> None:
    # Load the (heavy) VAD model once per worker process, not per call.
    proc.userdata["vad"] = silero.VAD.load()


async def entrypoint(ctx: JobContext) -> None:
    s = get_settings()
    store = LeadStore()

    dial = parse_metadata(ctx.job.metadata)
    logger.info("dispatch received: lead=%s phone=%s name=%s room=%s",
                dial.lead_id, dial.phone, dial.name, ctx.room.name)

    userdata = UserData(dial=dial, store=store)

    agent = QualificationAgent(
        instructions=system_prompt(
            agent_name=s.agent_display_name,
            brokerage=s.brokerage_name,
            lead_name=dial.name,
        )
    )

    session: AgentSession[UserData] = AgentSession(
        userdata=userdata,
        stt=deepgram.STT(model=s.deepgram_model, language=s.deepgram_language),
        llm=build_llm(),
        tts=build_tts(),
        vad=ctx.proc.userdata["vad"],
        turn_detection=MultilingualModel(),
        # Turn-detection tuning to minimise being cut off (the #1 quality killer):
        # require a real interruption, and let the contextual detector decide the
        # end of a turn within these bounds instead of trigger-happy VAD silence.
        min_interruption_duration=0.5,
        min_endpointing_delay=0.6,
        max_endpointing_delay=5.0,
        allow_interruptions=True,
    )

    _wire_observability(session, userdata)

    # ---- Finalization: score + persist on shutdown ----------------------
    async def finalize() -> None:
        if userdata.finalized:
            return
        userdata.finalized = True
        try:
            if userdata.outcome in ("no_answer", "failed"):
                await store.update_lead(dial.lead_id, {"call_status": userdata.outcome})
                return

            transcript = _build_transcript(session)

            if userdata.outcome == "voicemail":
                await store.update_lead(
                    dial.lead_id,
                    {"call_status": "voicemail", "transcript": transcript},
                )
                return

            scored = await score_lead(transcript, userdata.captured)
            patch = {
                "call_status": "completed",
                "transcript": transcript,
                "qualified": scored["qualified"],
                "score": scored["score"],
                "intent": scored["intent"],
                "property_type": scored["property_type"],
                "budget": scored["budget"],
                "location": scored["location"],
                "timeline": scored["timeline"],
                "financing": scored["financing"],
                "callback_time": scored["callback_time"],
                "consent": scored["consent"],
                "summary": scored["summary"],
            }
            await store.update_lead(dial.lead_id, patch)
            logger.info("finalized lead=%s score=%s qualified=%s interruptions=%d",
                        dial.lead_id, scored["score"], scored["qualified"], userdata.interruptions)
        finally:
            await store.aclose()

    ctx.add_shutdown_callback(finalize)

    # End the call when the human hangs up (SIP participant disconnects).
    @ctx.room.on("participant_disconnected")
    def _on_disconnect(participant: Any) -> None:
        if participant.identity == dial.participant_identity:
            logger.info("lead hung up (lead=%s)", dial.lead_id)
            ctx.shutdown(reason="lead disconnected")

    await ctx.connect()

    # Start the session concurrently with dialing so there's zero dead air the
    # instant the call connects.
    session_started = asyncio.create_task(
        session.start(
            agent=agent,
            room=ctx.room,
            room_input_options=RoomInputOptions(
                # For telephony you'll typically also enable BVCTelephony noise
                # cancellation on LiveKit Cloud; see README.
            ),
        )
    )

    # ---- Place the outbound SIP call ------------------------------------
    if not s.sip_trunk_id:
        logger.error("LIVEKIT_SIP_TRUNK_ID is not set; cannot place outbound call.")
        userdata.outcome = "failed"
        ctx.shutdown(reason="no sip trunk configured")
        return

    try:
        await ctx.api.sip.create_sip_participant(
            api.CreateSIPParticipantRequest(
                room_name=ctx.room.name,
                sip_trunk_id=s.sip_trunk_id,
                sip_call_to=dial.phone,
                participant_identity=dial.participant_identity,
                participant_name=dial.name or dial.phone,
                wait_until_answered=True,
            )
        )
    except api.TwirpError as e:
        code = e.metadata.get("sip_status_code") if e.metadata else None
        logger.warning("SIP dial failed (lead=%s) status=%s msg=%s", dial.lead_id, code, e.message)
        # 480/486/487/603 etc. -> treat as no-answer/declined.
        userdata.outcome = "no_answer"
        await store.update_lead(dial.lead_id, {"call_status": "no_answer"})
        ctx.shutdown(reason="sip dial failed")
        return
    except Exception as e:  # noqa: BLE001
        logger.error("Unexpected error placing SIP call (lead=%s): %s", dial.lead_id, e)
        userdata.outcome = "failed"
        ctx.shutdown(reason="sip error")
        return

    await session_started
    await store.update_lead(dial.lead_id, {"call_status": "calling"})

    # Deliver the opening line immediately — identity + purpose up front (compliance).
    opening = _opening_line(s.agent_display_name, s.brokerage_name, dial.name)
    await session.say(opening, allow_interruptions=True)

    # Safety valve: never let a call run forever.
    async def _max_duration_guard() -> None:
        await asyncio.sleep(s.max_call_duration_s)
        logger.info("max call duration reached; ending (lead=%s)", dial.lead_id)
        ctx.shutdown(reason="max duration")

    asyncio.create_task(_max_duration_guard())


def _opening_line(agent_name: str, brokerage: str, lead_name: str | None) -> str:
    if lead_name:
        return (
            f"Hi, am I speaking with {lead_name}? This is {agent_name} calling from "
            f"{brokerage}, about a property enquiry you made recently."
        )
    return (
        f"Hi there, this is {agent_name} calling from {brokerage}, about a property "
        f"enquiry you made recently. Do you have a quick moment?"
    )


def _wire_observability(session: AgentSession, userdata: UserData) -> None:
    """Structured per-turn logging + interruption tracking + usage metrics."""
    usage = metrics.UsageCollector()

    @session.on("user_input_transcribed")
    def _on_user_transcript(ev: Any) -> None:
        if getattr(ev, "is_final", False):
            text = getattr(ev, "transcript", "")
            logger.info("[turn] user: %s", text)
            # Voicemail safety net: a long, voicemail-flavoured first utterance.
            low = text.lower()
            if any(h in low for h in _VOICEMAIL_HINTS):
                logger.info("voicemail hint detected in transcript")
                asyncio.create_task(_go_to_voicemail(session, userdata))

    @session.on("conversation_item_added")
    def _on_item(ev: Any) -> None:
        item = getattr(ev, "item", None)
        role = getattr(item, "role", None)
        if role == "assistant":
            logger.info("[turn] agent: %s", getattr(item, "text_content", ""))

    @session.on("speech_created")
    def _on_speech(ev: Any) -> None:  # noqa: ANN001
        logger.debug("speech_created source=%s", getattr(ev, "source", "?"))

    @session.on("agent_state_changed")
    def _on_agent_state(ev: Any) -> None:
        old = getattr(ev, "old_state", None)
        new = getattr(ev, "new_state", None)
        # An interruption shows up as a jump out of "speaking" back to "listening".
        if old == "speaking" and new == "listening":
            userdata.interruptions += 1
            logger.info("[interruption] agent stopped speaking (count=%d)", userdata.interruptions)

    @session.on("metrics_collected")
    def _on_metrics(ev: MetricsCollectedEvent) -> None:
        metrics.log_metrics(ev.metrics)
        usage.collect(ev.metrics)


if __name__ == "__main__":
    # Resolve the agent name without constructing full Settings, so utility
    # subcommands (download-files, etc.) work before the env is filled in.
    import os

    cli.run_app(
        WorkerOptions(
            entrypoint_fnc=entrypoint,
            prewarm_fnc=prewarm,
            # Must match the name the dashboard dispatches to (web/lib/livekit.ts).
            agent_name=os.getenv("AGENT_NAME", "outbound-caller"),
        )
    )
