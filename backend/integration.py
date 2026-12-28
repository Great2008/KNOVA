"""Signed internal endpoints used by SAGE for cross-platform account checks."""
import hashlib
import hmac
import json
import re
import time

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field, ValidationError

import db
from config import INTEGRATION_SECRET

router = APIRouter(prefix="/api/integration", tags=["internal integration"])
MAX_CLOCK_SKEW_SECONDS = 300


class EmailCheck(BaseModel):
    email: str = Field(min_length=3, max_length=254)


def signature_for(secret: str, timestamp: str, action: str, body: bytes) -> str:
    return hmac.new(
        secret.encode(), f"{timestamp}.{action}.".encode() + body, hashlib.sha256
    ).hexdigest()


def signature_is_valid(
    secret: str,
    action: str,
    timestamp: str,
    signature: str,
    body: bytes,
    now: float | None = None,
) -> bool:
    try:
        sent_at = int(timestamp)
    except (TypeError, ValueError):
        return False
    if abs((now if now is not None else time.time()) - sent_at) > MAX_CLOCK_SKEW_SECONDS:
        return False
    expected = signature_for(secret, timestamp, action, body)
    return hmac.compare_digest(expected, signature)


async def signed_email_check(
    request: Request,
    x_timestamp: str = Header(),
    x_signature: str = Header(),
) -> bytes:
    if len(INTEGRATION_SECRET) < 32:
        raise HTTPException(503, "Account integration is not configured")
    body = await request.body()
    if not signature_is_valid(
        INTEGRATION_SECRET, "email.active", x_timestamp, x_signature, body
    ):
        raise HTTPException(401, "Invalid integration signature")
    return body


@router.post("/email/active")
async def active_email(body: bytes = Depends(signed_email_check)):
    try:
        data = EmailCheck.model_validate_json(body)
    except ValidationError:
        raise HTTPException(422, "Invalid email check request")

    email = data.email.strip().casefold()
    if not re.fullmatch(r"[^@\\s]+@[^@\\s]+\\.[^@\\s]+", email):
        raise HTTPException(422, "Enter a valid email address")

    try:
        active = await db.pool().fetchval(
            """
            select exists (
                select 1
                from auth.users u
                join public.profiles p on p.id = u.id
                where lower(trim(u.email)) = $1
                  and p.status::text = 'active'
            )
            """,
            email,
        )
    except Exception:
        # Fail closed: an unavailable account lookup must never permit a duplicate.
        raise HTTPException(503, "Could not verify account status. Try again shortly")

    return {"active": bool(active)}
