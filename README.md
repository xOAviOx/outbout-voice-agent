# Outbound Lead-Qualification Voice Agent (Real Estate)

A production-grade outbound calling voice agent that auto-dials real-estate leads,
qualifies them through a natural, low-latency, interruptible phone conversation,
and writes a structured, scored lead record. It places **live** calls — no mocks,
no simulated audio.

```
┌────────────┐   POST /api/dispatch    ┌──────────────────┐   agent dispatch   ┌─────────────────┐
│  Dashboard │ ──────────────────────► │  Next.js API      │ ─────────────────► │  LiveKit Cloud   │
│ (Next.js)  │ ◄── Supabase realtime ─ │  (LiveKit + Supa) │                    │   (rooms/SIP)    │
└────────────┘                         └──────────────────┘                    └────────┬────────┘
       ▲                                         ▲                                       │ dispatch
       │ reads/realtime                          │ writes                                ▼
       │                                  ┌──────────────┐    SIP (Twilio trunk)  ┌─────────────────┐
       └───────────── Supabase ◄──────────│ Agent worker │ ─────────────────────► │   Lead's phone   │
                       (Postgres)         │  (Python)    │   Deepgram·LLM·11Labs  └─────────────────┘
                                          └──────────────┘
```

**Stack:** LiveKit Agents (Python) · Twilio SIP via LiveKit SIP · Deepgram Nova-3 STT ·
Gemini 2.5 Flash LLM (swappable to GPT-5-class) · ElevenLabs Flash v2.5 TTS
(swappable to Cartesia Sonic-3) · LiveKit semantic turn detector + Silero VAD ·
Supabase (Postgres) · Next.js 15 + Tailwind v4 dashboard.

## Repo layout

```
/agent          Python LiveKit Agents worker (the voice agent)
/web            Next.js 15 dashboard + dispatch API
/supabase       SQL migrations
README.md
```

---

## 1. Supabase

1. Create a project at [supabase.com](https://supabase.com).
2. Open the **SQL Editor** and run `supabase/migrations/0001_init.sql`. This
   creates the `leads` table, the `updated_at` trigger, realtime publication, and
   RLS (anon read-only; all writes go through the service key).
3. From **Project Settings → API**, copy:
   - `Project URL` → `SUPABASE_URL` / `NEXT_PUBLIC_SUPABASE_URL`
   - `anon` public key → `NEXT_PUBLIC_SUPABASE_ANON_KEY`
   - `service_role` secret key → `SUPABASE_SERVICE_KEY` (server only — never ship to the browser)

> Realtime is enabled in the migration via `alter publication supabase_realtime add table leads;`.

## 2. LiveKit Cloud + SIP

1. Create a project at [cloud.livekit.io](https://cloud.livekit.io).
2. **Settings → Keys**: create an API key/secret →
   `LIVEKIT_URL` (the `wss://…` URL), `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`.
3. Install the LiveKit CLI and authenticate:
   ```bash
   # macOS: brew install livekit-cli   |   Windows: scoop install livekit-cli
   lk cloud auth
   ```
4. SIP is enabled by default on LiveKit Cloud. You'll create the **outbound trunk**
   in the Twilio step below.

## 3. Twilio SIP trunk (outbound)

You need a Twilio number with voice + an **Elastic SIP Trunk** that LiveKit dials through.

1. In Twilio, buy a voice-capable number → `TWILIO_PHONE_NUMBER` (this is your caller ID).
2. **Elastic SIP Trunking → Trunks → Create**.
3. Under the trunk's **Termination** tab, set a Termination SIP URI, e.g.
   `your-trunk.pstn.twilio.com`. Add **Credential List** auth (username/password) —
   note these; LiveKit uses them to authenticate outbound calls.
4. Create the LiveKit **outbound trunk** pointing at that Termination URI:
   ```bash
   lk sip outbound create \
     --name "twilio-outbound" \
     --address "your-trunk.pstn.twilio.com" \
     --numbers "+1XXXXXXXXXX" \
     --auth-username "YOUR_TWILIO_TERMINATION_USER" \
     --auth-password "YOUR_TWILIO_TERMINATION_PASS"
   ```
   The command prints a trunk id `ST_…` → `LIVEKIT_SIP_TRUNK_ID` in `agent/.env`.

> **Swapping to Telnyx later:** create a Telnyx outbound voice profile + SIP
> connection, run the same `lk sip outbound create` against the Telnyx FQDN, and
> point `LIVEKIT_SIP_TRUNK_ID` at the new trunk. No code changes — the telephony
> seam lives entirely in the worker's `create_sip_participant` call.

## 4. Provider keys

- **Deepgram** ([console.deepgram.com](https://console.deepgram.com)) → `DEEPGRAM_API_KEY`
- **ElevenLabs** ([elevenlabs.io](https://elevenlabs.io)) → `ELEVENLABS_API_KEY`
  (optionally set `ELEVENLABS_VOICE_ID`)
- **LLM:** Google AI Studio → `GOOGLE_API_KEY` (default), or OpenAI → `OPENAI_API_KEY`
- **Cartesia** (optional TTS swap) → `CARTESIA_API_KEY`

---

## 5. Run the agent worker (Python)

```bash
cd agent
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env        # then fill it in (Windows: copy .env.example .env)

# One-time: download the turn-detector + VAD model weights.
python agent.py download-files

# Prove conversation quality in a LiveKit room first (no telephony):
python agent.py console      # talk to the agent in your terminal

# Run the worker in dev mode (registers with LiveKit, waits for dispatches):
python agent.py dev
```

- `console` runs the full STT→LLM→TTS loop against your mic/speakers so you can
  tune voice, latency, and turn-taking **before** wiring up phones.
- `dev` connects the worker to LiveKit Cloud and waits for the dashboard to
  dispatch outbound calls.

**Deploy to LiveKit Cloud** (recommended): from `/agent`, `lk agent create` then
`lk agent deploy` (LiveKit builds the worker and runs it managed). Alternatively
run `python agent.py start` on a Render/Fly worker with the same env vars.

## 6. Run the dashboard (Next.js)

```bash
cd web
npm install
cp .env.example .env.local   # fill in LiveKit + Supabase (Windows: copy ...)
npm run dev                  # http://localhost:3000
```

Deploy to Vercel: import `/web`, set the same env vars in the Vercel project,
deploy. The dispatch route runs server-side and talks to LiveKit Cloud.

---

## 7. Fire one live test call (end to end)

1. **Supabase** migrated, keys in both `agent/.env` and `web/.env.local`.
2. **Agent worker** running and registered: `cd agent && python agent.py dev`
   (you should see it connect to LiveKit and log `registered worker`).
3. **Dashboard** running: `cd web && npm run dev` → open http://localhost:3000.
4. Click **Add lead**, enter your own mobile in E.164 (e.g. `+14155550123`), save.
5. Click **Call now** on that row.
   - The row flips to **Calling** (live via realtime).
   - The worker dials you over the Twilio trunk; your phone rings.
   - Answer — you'll hear the opening line immediately, then a real qualification chat.
6. Hang up (or let the agent close). The row updates to **Completed** with a
   **score chip** (hot/warm/cold). Open the row drawer to see captured fields,
   the agent summary, and the full transcript.

If no one answers, the row becomes **No answer**; an answering machine → **Voicemail**
(a short scripted message is left).

---

## Swaps (one-line config changes)

| Swap | Where | Change |
|------|-------|--------|
| **TTS** ElevenLabs ↔ Cartesia | `agent/.env` | `TTS_PROVIDER=elevenlabs` → `cartesia` (+ `CARTESIA_API_KEY`) |
| **LLM** Gemini ↔ GPT-5-class | `agent/.env` | `LLM_PROVIDER=google` → `openai`, set `LLM_MODEL` (+ `OPENAI_API_KEY`) |
| **Scoring model** | `agent/.env` | `SCORING_MODEL=…` (heavier model for the final JSON pass only) |
| **Telephony** Twilio → Telnyx | `lk sip outbound create` | repoint `LIVEKIT_SIP_TRUNK_ID` |

## Latency & turn-taking notes

- The opening line plays the instant the call connects (TTS `session.say` fired
  right after answer) — no dead air.
- Live turns use the **fast** model tier and stream LLM → TTS for sub-second
  response-to-first-audio. The **heavier** model is used only once, at the end,
  for structured scoring.
- Turn detection uses LiveKit's **contextual turn detector** + Silero VAD.
  `min_interruption_duration`, `min_endpointing_delay`, and `max_endpointing_delay`
  in `agent/agent.py` are tuned to minimise false interruptions (being cut off is
  the #1 thing that makes these calls sound bad). False-positive interruptions are
  counted and logged per call (`[interruption]` log lines).
- On LiveKit Cloud, enable **BVCTelephony** noise cancellation in
  `RoomInputOptions` for cleaner STT over phone audio.

## Compliance (read before dialing real people)

This agent dials real phone numbers. You are responsible for lawful use:

- **Consent:** only call leads who opted in / enquired. Keep proof of consent.
- **India TRAI / DND:** honour the National Do-Not-Disturb (DND) registry and any
  client DNC list. Do not call DND-registered numbers without explicit consent.
- **Identify up front:** the agent states the caller name and brokerage and the
  purpose of the call in its opening line (built into the prompt).
- **Permitted hours:** only dial within legally permitted calling hours for the
  destination region.
- **Instant opt-out:** any "not interested" / "do not call" is honoured
  immediately via the `flag_not_interested` tool — the agent stops, marks the lead
  (`consent=false`), and closes politely. The opt-out is persisted on the lead row.

Build a suppression/DNC check into your dispatch flow before going to production.
