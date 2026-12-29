import hashlib
import hmac
import json
import logging
import re
import time
from uuid import UUID, uuid4

import asyncpg
import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

import db
from accounts import account_view
from auth import current_user
from config import INTEGRATION_SECRET, POLICY_VERSION, SAGE_INTEGRATION_URL

router = APIRouter(prefix="/api/school", tags=["school"])
log = logging.getLogger("uvicorn.error")
UNREACHABLE = "Your school's system is not reachable right now. Try again shortly"
CODE_PATTERN = re.compile(r"^[A-HJ-NP-Z2-9]{8}$")

SHOWN = "select id, link_ref, status, created_at as linked_at, institution_name as institution, class_name, class_id from school_links "
CURRENT = SHOWN + "where user_id = $1 and status in ('pending_school', 'active', 'rejected') order by id desc limit 1"


class Join(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    school_code: str = Field(min_length=8, max_length=14)
    class_id: UUID
    agree: bool


def public(row) -> dict | None:
    if row is None:
        return None
    view = dict(row)
    view.pop("link_ref", None)
    return view


async def sage_post(action: str, path: str, payload: dict) -> httpx.Response:
    """Sends a signed request to SAGE. The signature covers the time, the action and the body."""
    if not (SAGE_INTEGRATION_URL and INTEGRATION_SECRET):
        raise HTTPException(503, "School linking is not available yet")
    body = json.dumps(payload, separators=(",", ":")).encode()
    stamp = str(int(time.time()))
    signature = hmac.new(INTEGRATION_SECRET.encode(), f"{stamp}.{action}.".encode() + body, hashlib.sha256).hexdigest()
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            return await client.post(
                f"{SAGE_INTEGRATION_URL}{path}",
                content=body,
                headers={"Content-Type": "application/json", "X-Timestamp": stamp, "X-Signature": signature},
            )
    except httpx.HTTPError as error:
        log.error("SAGE request failed: %s", type(error).__name__)
        raise HTTPException(503, UNREACHABLE)


def detail_of(res: httpx.Response) -> str:
    try:
        return str(res.json().get("detail", ""))
    except (ValueError, AttributeError):
        return ""


async def tell_sage_revoked(link_ref) -> bool:
    try:
        res = await sage_post("links.revoke", "/links/revoke", {"link_ref": str(link_ref)})
    except HTTPException:
        return False
    # "Link not found" means SAGE has no record, so nothing is left to remove. Any other 404 is a wrong URL.
    return res.status_code == 200 or (res.status_code == 404 and detail_of(res) == "Link not found")


async def retry_pending_revokes(user_id) -> None:
    rows = await db.pool().fetch(
        "select id, link_ref from school_links where user_id = $1 and status = 'revoked' and sage_revoked_at is null limit 3", user_id
    )
    for row in rows:
        if await tell_sage_revoked(row["link_ref"]):
            await db.pool().execute("update school_links set sage_revoked_at = now() where id = $1", row["id"])


async def refresh_from_sage(row):
    """Asks SAGE what the school decided. If SAGE is unreachable, the last known state is shown."""
    try:
        res = await sage_post("links.status", "/links/status", {"link_ref": str(row["link_ref"])})
    except HTTPException:
        return row
    if res.status_code != 200:
        log.error("SAGE status check returned %s %r", res.status_code, detail_of(res))
        return row
    data = res.json()
    if data["status"] == row["status"] and data.get("class_name") == row["class_name"]:
        return row
    revoked = data["status"] == "revoked"
    await db.pool().execute(
        "update school_links set status = $2, class_name = $3, "
        "revoked_at = case when $4 then now() else revoked_at end, sage_revoked_at = case when $4 then now() else sage_revoked_at end where id = $1",
        row["id"], data["status"], data.get("class_name"), revoked,
    )
    return {**dict(row), "status": data["status"], "class_name": data.get("class_name")}


@router.get("")
async def my_link(user: dict = Depends(current_user)):
    await retry_pending_revokes(user["id"])
    row = await db.pool().fetchrow(CURRENT, user["id"])
    if row and row["status"] in ("pending_school", "active"):
        row = await refresh_from_sage(row)
        if row["status"] == "revoked":
            row = None
    if row is None:
        pending = await db.pool().fetchrow(
            """select institution_name as institution, class_name, status
               from public.school_link_consents
               where student_user_id = $1 and status = 'pending_guardian'
               order by requested_at desc limit 1""",
            user["id"],
        )
        if pending:
            return dict(pending)
    return public(row)


@router.get("/classes")
async def list_classes(school_code: str, user: dict = Depends(current_user)):
    code = "".join(ch for ch in school_code.upper() if ch.isalnum())
    if not CODE_PATTERN.match(code):
        raise HTTPException(404, "That school code is not valid")
    res = await sage_post("links.classes", "/links/classes", {"school_code": code})
    if res.status_code == 404:
        raise HTTPException(404, "That school code is not valid, or the school has no active classes")
    if res.status_code != 200:
        log.error("SAGE class lookup failed: status %s, detail %r", res.status_code, detail_of(res))
        raise HTTPException(503, UNREACHABLE)
    return res.json()


@router.post("/join")
async def create_link_for_student(student_id, school_code: str, class_id: UUID, terms_version: str):
    """Create the SAGE request only after the student/guardian consent gate has passed."""
    me = await account_view(student_id)
    if await db.pool().fetchval(
        "select 1 from school_links where user_id = $1 and status in ('pending_school', 'active')",
        student_id,
    ):
        raise HTTPException(409, "You already have a school request or link. Leave it before you send another")
    link_ref = uuid4()
    res = await sage_post(
        "links.request",
        "/links/request",
        {"school_code": school_code, "link_ref": str(link_ref),
         "display_name": me["full_name"] or "Student", "class_id": str(class_id),
         "terms_version": terms_version},
    )
    if res.status_code == 404 and detail_of(res) == "Invalid code":
        raise HTTPException(404, "That school code is no longer valid")
    if res.status_code == 422:
        raise HTTPException(422, "Choose a class offered by this school")
    if res.status_code != 200:
        log.error("SAGE refused the link request: status %s, detail %r", res.status_code, detail_of(res))
        raise HTTPException(503, UNREACHABLE)
    school_data = res.json()
    try:
        await db.pool().execute(
            "insert into school_links (link_ref, user_id, institution_name, class_name, class_id, admission_number, status, terms_version) values ($1, $2, $3, $4, $5, NULL, $6, $7)",
            link_ref, student_id, school_data["institution"], school_data.get("class_name"),
            class_id, school_data["status"], terms_version,
        )
    except asyncpg.UniqueViolationError:
        await tell_sage_revoked(link_ref)
        raise HTTPException(409, "You already have a school request or link. Leave it before you send another")
    return public(await db.pool().fetchrow(CURRENT, student_id))


@router.post("/join")
async def join(body: Join, user: dict = Depends(current_user)):
    if not body.agree:
        raise HTTPException(422, "Tick the box to agree before you send your request")
    me = await account_view(user["id"])
    if me["is_minor"] is None:
        raise HTTPException(409, "Add your date of birth in your profile first")
    if not me["terms_accepted"]:
        raise HTTPException(409, "Accept the terms before you join a school")
    code = "".join(ch for ch in body.school_code.upper() if ch.isalnum())
    if not CODE_PATTERN.match(code):
        raise HTTPException(404, "That school code is not valid")
    if await db.pool().fetchval(
        "select 1 from school_links where user_id = $1 and status in ('pending_school', 'active')",
        user["id"],
    ):
        raise HTTPException(409, "You already have a school request or link. Leave it before you send another")

    # Resolve school/class labels without disclosing the student's identity to SAGE.
    classes_response = await sage_post("links.classes", "/links/classes", {"school_code": code})
    if classes_response.status_code == 404:
        raise HTTPException(404, "That school code is not valid, or the school has no active classes")
    if classes_response.status_code != 200:
        raise HTTPException(503, UNREACHABLE)
    school_data = classes_response.json()
    selected = next((item for item in school_data.get("classes", []) if str(item.get("id")) == str(body.class_id)), None)
    if selected is None:
        raise HTTPException(422, "Choose a class offered by this school")

    if me["is_minor"]:
        await db.pool().execute(
            "update school_links set status = 'revoked', revoked_at = now() where user_id = $1 and status = 'rejected'",
            user["id"],
        )
        has_guardian = await db.pool().fetchval(
            "select 1 from public.guardian_links where student_user_id = $1 and status = 'active' limit 1",
            user["id"],
        )
        if not has_guardian:
            raise HTTPException(409, "A verified parent or guardian must be linked to your KNOVA account before you can request a school connection")
        try:
            await db.pool().execute(
                """insert into public.school_link_consents
                   (student_user_id, institution_name, class_name, school_code, class_id, terms_version)
                   values ($1, $2, $3, $4, $5, $6)""",
                user["id"], school_data["institution"], selected["name"], code,
                body.class_id, POLICY_VERSION,
            )
        except asyncpg.UniqueViolationError:
            raise HTTPException(409, "You already have a school connection request awaiting guardian approval")
        return {
            "status": "pending_guardian",
            "institution": school_data["institution"],
            "class_name": selected["name"],
        }

    # An earlier rejected request is closed when the student tries again.
    await db.pool().execute(
        "update school_links set status = 'revoked', revoked_at = now() where user_id = $1 and status = 'rejected'",
        user["id"],
    )
    return await create_link_for_student(user["id"], code, body.class_id, POLICY_VERSION)


@router.post("/leave")
async def leave(user: dict = Depends(current_user)):
    # Leaving takes effect here first, so nothing more is shared even if SAGE cannot be reached.
    row = await db.pool().fetchrow(
        "update school_links set status = 'revoked', revoked_at = now() "
        "where user_id = $1 and status in ('pending_school', 'active', 'rejected') returning id, link_ref",
        user["id"],
    )
    if row is None:
        raise HTTPException(404, "You do not have a school request or link")
    notified = await tell_sage_revoked(row["link_ref"])
    if notified:
        await db.pool().execute("update school_links set sage_revoked_at = now() where id = $1", row["id"])
    return {"ok": True, "school_notified": notified}
