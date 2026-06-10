"""Parsing of the job metadata the dashboard hands to the worker on dispatch.

The dashboard sends a JSON blob like:
    {"lead_id": "...", "phone": "+14155550123", "name": "Jordan"}

We keep this tolerant: if metadata is malformed we still return a usable object
so the worker can fail cleanly rather than crash on startup.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass

logger = logging.getLogger("agent.metadata")

# A safe-ish identity derived from the phone number for the SIP participant.
_IDENTITY_RE = re.compile(r"[^a-zA-Z0-9_-]")


@dataclass
class LeadDialInfo:
    lead_id: str
    phone: str
    name: str | None

    @property
    def participant_identity(self) -> str:
        digits = _IDENTITY_RE.sub("", self.phone) or "lead"
        return f"sip-{digits}"


def parse_metadata(raw: str | None) -> LeadDialInfo:
    if not raw:
        logger.warning("empty job metadata")
        return LeadDialInfo(lead_id="", phone="", name=None)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        logger.error("job metadata is not valid JSON: %r", raw)
        return LeadDialInfo(lead_id="", phone="", name=None)

    phone = str(data.get("phone") or data.get("phone_number") or "").strip()
    name = data.get("name")
    return LeadDialInfo(
        lead_id=str(data.get("lead_id") or data.get("leadId") or ""),
        phone=phone,
        name=str(name).strip() if name else None,
    )
