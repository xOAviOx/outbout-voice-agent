"""Supabase persistence for the agent worker.

We talk to PostgREST directly with httpx and the service-role key. This avoids
pulling the sync supabase client into an async event loop and keeps the surface
tiny: one update-by-id call, used for incremental field saves and the final
upsert of the scored result + transcript.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from config import get_settings

logger = logging.getLogger("agent.db")


class LeadStore:
    def __init__(self) -> None:
        s = get_settings()
        self._base = f"{s.supabase_url.rstrip('/')}/rest/v1"
        self._headers = {
            "apikey": s.supabase_service_key,
            "Authorization": f"Bearer {s.supabase_service_key}",
            "Content-Type": "application/json",
            "Prefer": "return=representation",
        }
        self._client = httpx.AsyncClient(timeout=10.0)

    async def aclose(self) -> None:
        await self._client.aclose()

    async def update_lead(self, lead_id: str, patch: dict[str, Any]) -> bool:
        """Patch a lead row by id. Returns True on success, never raises into the call."""
        if not lead_id:
            logger.warning("update_lead called without a lead_id; skipping (patch=%s)", patch)
            return False
        try:
            resp = await self._client.patch(
                f"{self._base}/leads",
                params={"id": f"eq.{lead_id}"},
                headers=self._headers,
                json=patch,
            )
            resp.raise_for_status()
            return True
        except httpx.HTTPError as e:
            # Persistence must never crash a live call. Log and move on.
            logger.error("Supabase update failed for lead %s: %s", lead_id, e)
            return False
