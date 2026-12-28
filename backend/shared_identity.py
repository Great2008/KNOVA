"""Account migration endpoints for the shared SAGE/KNOVA identity authority."""
import hashlib
import hmac
import json
import time
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException

import db
from auth import legacy_current_user
from config import INTEGRATION_SECRET, SAGE_INTEGRATION_URL

router = APIRouter(prefix="/api/identity", tags=["shared identity"])
MAX_CLOCK_SKEW_SECONDS = 300


def signature_for(secret: str, timestamp: str, action: str, body: bytes) -> str:
    return hmac.new(
        secret.encode(),
        f"{timestamp}.{action}.".encode() + body,
        hashlib.sha256,
    ).hexdigest()


@router.post("/migrate")
async def migrate_legacy_knova_account(user: dict = Depends(legacy_current_user)):
    """Link an authenticated legacy KNOVA account to a central SAGE identity.

    The old KNOVA password is never sent to this endpoint or stored. SAGE creates
    a central account with a random temporary password and sends a recovery email.
    The user can choose the same password during that one-time reset.
    """
    if len(INTEGRATION_SECRET) < 32 or not SAGE_INTEGRATION_URL:
        raise HTTPException(503, "Shared account migration is not configured")
    if user["role"] not in ("student", "guardian", "admin"):
        raise HTTPException(403, "This account type cannot be migrated through this flow")

    payload = {
        "knova_user_id": str(user["id"]),
        "email": user["email"].strip().casefold(),
        "full_name": user.get("full_name") or "",
        "knova_role": user["role"],
    }
    body = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
    timestamp = str(int(time.time()))
    signature = signature_for(INTEGRATION_SECRET, timestamp, "knova.account.migrate", body)

    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            response = await client.post(
                f"{SAGE_INTEGRATION_URL}/knova-account-migration",
                content=body,
                headers={
                    "Content-Type": "application/json",
                    "X-Timestamp": timestamp,
                    "X-Signature": signature,
                },
            )
        if response.status_code == 409:
            return {"status": "already_exists"}
        response.raise_for_status()
        result = response.json()
    except (httpx.HTTPError, ValueError) as error:
        # Do not log request bodies, email addresses, or credentials.
        raise HTTPException(503, "Could not start account migration. Please try again shortly") from error

    try:
        central_user_id = UUID(result["central_user_id"])
    except (KeyError, TypeError, ValueError):
        raise HTTPException(502, "SAGE returned an invalid migration response")

    async with db.pool().acquire() as conn, conn.transaction():
        await conn.execute(
            """insert into public.identity_links
                 (central_user_id, knova_user_id, link_method)
               values ($1, $2, 'account_migration')
               on conflict (central_user_id) do nothing""",
            central_user_id,
            user["id"],
        )
        linked = await conn.fetchrow(
            "select knova_user_id from public.identity_links where central_user_id = $1",
            central_user_id,
        )
        if linked is None or linked["knova_user_id"] != user["id"]:
            raise HTTPException(409, "This account is already linked to another KNOVA profile")

    return {"status": "created", "password_setup_email_sent": bool(result.get("password_setup_email_sent"))}
