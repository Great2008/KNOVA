import hashlib
import hmac
import json
import logging
import time
from functools import lru_cache
from uuid import UUID

import httpx
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

import db
from config import IDENTITY_SUPABASE_PUBLISHABLE_KEY, IDENTITY_SUPABASE_URL, INTEGRATION_SECRET, SAGE_INTEGRATION_URL, SUPABASE_URL

LOCAL_ISSUER = f"{SUPABASE_URL.rstrip('/')}/auth/v1"
CENTRAL_ISSUER = f"{IDENTITY_SUPABASE_URL.rstrip('/')}/auth/v1" if IDENTITY_SUPABASE_URL else ""
log = logging.getLogger("uvicorn.error")
bearer = HTTPBearer()


def allowed_issuers() -> set[str]:
    issuers = {LOCAL_ISSUER}
    if CENTRAL_ISSUER:
        issuers.add(CENTRAL_ISSUER)
    return issuers


def initial_role(metadata: dict | None) -> str:
    # This is a one-time KNOVA profile default only. Never grant staff/admin roles
    # from token metadata; all later authorization reads the database profile.
    return "guardian" if (metadata or {}).get("account_type") == "guardian" else "student"


@lru_cache(maxsize=4)
def _jwks_client(issuer: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(f"{issuer}/.well-known/jwks.json", cache_keys=True)


def verify_access_token(token: str) -> dict:
    try:
        unverified = jwt.decode(
            token,
            options={
                "verify_signature": False,
                "verify_exp": False,
                "verify_aud": False,
                "verify_iss": False,
            },
            algorithms=["ES256", "RS256"],
        )
        issuer = unverified.get("iss")
        if issuer not in allowed_issuers():
            raise HTTPException(401, "Untrusted sign-in provider")
        key = _jwks_client(issuer).get_signing_key_from_jwt(token).key
        return jwt.decode(
            token,
            key,
            algorithms=["ES256", "RS256"],
            audience="authenticated",
            issuer=issuer,
            options={"require": ["exp", "iat", "sub"]},
        )
    except HTTPException:
        raise
    except jwt.PyJWKClientConnectionError as error:
        log.warning("Cannot fetch trusted sign-in keys: %s", error)
        raise HTTPException(503, "Sign-in check is unavailable, try again")
    except jwt.PyJWTError as error:
        # Never log the bearer token.
        log.warning("Sign-in rejected (%s): %s", type(error).__name__, error)
        raise HTTPException(401, "Invalid or expired sign-in")


def token_user_id(credentials: HTTPAuthorizationCredentials = Depends(bearer)) -> UUID:
    return UUID(verify_access_token(credentials.credentials)["sub"])


async def _resolve_central_profile(central_user_id: UUID, claims: dict, access_token: str) -> UUID:
    email = (claims.get("email") or "").strip().casefold()
    if not email or claims.get("email_verified") is False:
        raise HTTPException(403, "Verify your email address with SAGE before using KNOVA")

    pool = db.pool()
    linked = await pool.fetchrow(
        "select knova_user_id from public.identity_links where central_user_id = $1",
        central_user_id,
    )
    if linked:
        return linked["knova_user_id"]

    # Verify the central identity and its confirmed email before attempting
    # any email-based account link. This network request is outside a DB transaction.
    if not IDENTITY_SUPABASE_PUBLISHABLE_KEY:
        raise HTTPException(503, "Central identity verification is not configured")
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            identity_response = await client.get(
                f"{IDENTITY_SUPABASE_URL}/auth/v1/user",
                headers={
                    "apikey": IDENTITY_SUPABASE_PUBLISHABLE_KEY,
                    "Authorization": f"Bearer {access_token}",
                },
            )
        if identity_response.status_code != 200:
            raise HTTPException(401, "Verify your SAGE email address before using KNOVA")
        identity = identity_response.json()
        confirmed_email = (identity.get("email") or "").strip().casefold()
        if (
            identity.get("email_confirmed_at") is None
            or confirmed_email != email
            or str(identity.get("id")) != str(central_user_id)
        ):
            raise HTTPException(403, "Verify your SAGE email address before using KNOVA")
    except httpx.HTTPError:
        raise HTTPException(503, "Could not verify your SAGE account. Please try again")

    async with pool.acquire() as conn, conn.transaction():
        # Recheck after verification to make simultaneous first logins idempotent.
        linked = await conn.fetchrow(
            "select knova_user_id from public.identity_links where central_user_id = $1",
            central_user_id,
        )
        if linked:
            return linked["knova_user_id"]

        matches = await conn.fetch(
            """select p.id
               from auth.users u
               join public.profiles p on p.id = u.id
               where lower(trim(u.email)) = $1
                 and u.email_confirmed_at is not null
                 and u.deleted_at is null
                 and p.status::text = 'active'
               limit 2""",
            email,
        )
        if len(matches) > 1:
            raise HTTPException(409, "More than one KNOVA profile matches this verified email. Contact support.")

        if matches:
            knova_user_id = matches[0]["id"]
            link_method = "verified_email"
        else:
            same_uuid = await conn.fetchrow(
                """select p.id from public.profiles p
                   join auth.users u on u.id = p.id
                   where p.id = $1 and lower(trim(u.email)) = $2
                     and u.email_confirmed_at is not null and u.deleted_at is null""",
                central_user_id,
                email,
            )
            if same_uuid:
                knova_user_id = central_user_id
                link_method = "same_uuid"
            else:
                collision = await conn.fetchval(
                    "select exists(select 1 from public.profiles where id = $1)",
                    central_user_id,
                )
                if collision:
                    raise HTTPException(409, "This identity cannot be linked automatically. Contact support.")
                metadata = claims.get("user_metadata") or {}
                full_name = (metadata.get("full_name") or claims.get("name") or "").strip() or None
                role = initial_role(metadata)
                await conn.execute(
                    """insert into public.profiles (id, role, full_name, status)
                       values ($1, $2::public.user_role, $3, 'active')
                       on conflict (id) do nothing""",
                    central_user_id,
                    role,
                    full_name,
                )
                knova_user_id = central_user_id
                link_method = "same_uuid"

        other_link = await conn.fetchrow(
            "select central_user_id from public.identity_links where knova_user_id = $1",
            knova_user_id,
        )
        if other_link and other_link["central_user_id"] != central_user_id:
            raise HTTPException(409, "This KNOVA profile is already linked to another SAGE identity")

        await conn.execute(
            """insert into public.identity_links (central_user_id, knova_user_id, link_method)
               values ($1, $2, $3)
               on conflict do nothing""",
            central_user_id,
            knova_user_id,
            link_method,
        )
        resolved = await conn.fetchrow(
            "select knova_user_id from public.identity_links where central_user_id = $1",
            central_user_id,
        )
        if resolved is None or resolved["knova_user_id"] != knova_user_id:
            raise HTTPException(409, "This SAGE identity is already linked to a different KNOVA profile")
        return resolved["knova_user_id"]


async def _ensure_sage_student_profile(central_user_id: UUID, profile_id: UUID, claims: dict) -> None:
    if not SAGE_INTEGRATION_URL or len(INTEGRATION_SECRET) < 32:
        return
    provisioned = await db.pool().fetchval(
        "select sage_profile_provisioned_at from public.identity_links where central_user_id = $1",
        central_user_id,
    )
    if provisioned is not None:
        return
    email = (claims.get("email") or "").strip().casefold()
    metadata = claims.get("user_metadata") or {}
    full_name = (metadata.get("full_name") or claims.get("name") or "").strip()
    body = json.dumps(
        {"central_user_id": str(central_user_id), "email": email, "full_name": full_name},
        separators=(",", ":"),
        sort_keys=True,
    ).encode()
    timestamp = str(int(time.time()))
    signature = hmac.new(
        INTEGRATION_SECRET.encode(),
        f"{timestamp}.knova.user.provision.".encode() + body,
        hashlib.sha256,
    ).hexdigest()
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.post(
                f"{SAGE_INTEGRATION_URL}/knova-user-provision",
                content=body,
                headers={
                    "Content-Type": "application/json",
                    "X-Timestamp": timestamp,
                    "X-Signature": signature,
                },
            )
        response.raise_for_status()
        await db.pool().execute(
            "update public.identity_links set sage_profile_provisioned_at = now() where central_user_id = $1",
            central_user_id,
        )
    except (httpx.HTTPError, ValueError) as error:
        # KNOVA access remains available; the idempotent provisioning call retries
        # on the user's next authenticated request.
        log.warning("SAGE profile provisioning is pending (%s)", type(error).__name__)


async def current_user(credentials: HTTPAuthorizationCredentials = Depends(bearer)) -> dict:
    claims = verify_access_token(credentials.credentials)
    central_user_id = UUID(claims["sub"])
    issuer = claims["iss"]
    profile_id = (
        await _resolve_central_profile(central_user_id, claims, credentials.credentials)
        if issuer == CENTRAL_ISSUER
        else central_user_id
    )
    row = await db.pool().fetchrow(
        """select id, role::text, status::text, full_name, phone, date_of_birth
           from public.profiles where id = $1""",
        profile_id,
    )
    if row is None:
        raise HTTPException(403, "No KNOVA profile is linked to this account")
    if row["status"] != "active":
        raise HTTPException(403, "This account is not active")
    email_verified = claims.get("email_verified", True)
    if issuer == LOCAL_ISSUER:
        local_confirmed = await db.pool().fetchval(
            "select email_confirmed_at is not null from auth.users where id = $1",
            central_user_id,
        )
        email_verified = bool(local_confirmed)
    if issuer == CENTRAL_ISSUER and row["role"] == "student":
        await _ensure_sage_student_profile(central_user_id, profile_id, claims)
    return {
        **dict(row),
        "email": claims.get("email"),
        "identity_id": str(central_user_id),
        "identity_issuer": issuer,
        "account_type": (claims.get("user_metadata") or {}).get("account_type"),
        "email_verified": email_verified,
    }


async def legacy_current_user(credentials: HTTPAuthorizationCredentials = Depends(bearer)) -> dict:
    """Only local KNOVA Auth sessions may enter the account-migration flow."""
    claims = verify_access_token(credentials.credentials)
    if claims.get("iss") != LOCAL_ISSUER:
        raise HTTPException(403, "A legacy KNOVA sign-in is required for account migration")
    user_id = UUID(claims["sub"])
    row = await db.pool().fetchrow(
        """select p.id, p.role::text, p.status::text, p.full_name,
                  u.email, u.email_confirmed_at
           from public.profiles p
           join auth.users u on u.id = p.id
           where p.id = $1""",
        user_id,
    )
    if row is None or row["email_confirmed_at"] is None:
        raise HTTPException(403, "Verify your existing KNOVA email before migrating")
    if row["status"] != "active":
        raise HTTPException(403, "This account is not active")
    return dict(row)


async def require_admin(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(403, "Admins only")
    return user
