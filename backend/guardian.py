from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

import db
from auth import current_user

router = APIRouter(prefix="/api/guardian", tags=["guardian"])


def age_on(born: date, today: date) -> int:
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


async def verified_account(user: dict):
    # A KNOVA session now comes from the central SAGE Auth authority. A valid
    # password session is issued only after the account's email is confirmed.
    email = (user.get("email") or "").strip()
    if not email or user.get("email_verified") is False:
        raise HTTPException(403, "Verify your SAGE email address before using the guardian portal")
    return {"email": email}


async def require_guardian(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "guardian":
        raise HTTPException(403, "Guardian account required")
    await verified_account(user)
    return user


@router.post("/activate")
async def activate_guardian(user: dict = Depends(current_user)):
    await verified_account(user)
    if user.get("account_type") != "guardian":
        raise HTTPException(403, "This account was not registered as a parent or guardian")
    if user["role"] not in ("student", "guardian"):
        raise HTTPException(409, "This account cannot be converted to a guardian account")
    await db.pool().execute(
        "update public.profiles set role = 'guardian' where id = $1 and role in ('student', 'guardian')",
        user["id"],
    )
    return {"role": "guardian", "email_verified": True}


@router.get("/requests")
async def pending_requests(user: dict = Depends(require_guardian)):
    account = await verified_account(user)
    rows = await db.pool().fetch(
        """select c.id as consent_id, c.created_at as requested_at, c.guardian_name,
                  p.id as student_id, p.full_name as student_name
           from public.consents c
           join public.profiles p on p.id = c.user_id
           where c.consent_type = 'guardian' and c.revoked_at is null
             and c.verified_at is null
             and lower(trim(c.guardian_contact)) = lower(trim($1))
             and p.date_of_birth is not null
             and p.date_of_birth > current_date - interval '18 years'
           order by c.created_at desc""",
        account["email"],
    )
    return [dict(row) for row in rows]


@router.post("/requests/{consent_id}/approve")
async def approve_request(consent_id: int, user: dict = Depends(require_guardian)):
    # current_user supplies a profile dictionary; passing only its UUID here
    # caused verified_account() to call .get() on a UUID and return HTTP 500.
    account = await verified_account(user)
    async with db.pool().acquire() as conn, conn.transaction():
        request = await conn.fetchrow(
            """select c.id, c.user_id, p.date_of_birth
               from public.consents c join public.profiles p on p.id = c.user_id
               where c.id = $1 and c.consent_type = 'guardian'
                 and c.revoked_at is null and c.verified_at is null
                 and lower(trim(c.guardian_contact)) = lower(trim($2))
               for update of c""",
            consent_id,
            account["email"],
        )
        if request is None:
            raise HTTPException(404, "This approval request is no longer available")
        if request["date_of_birth"] is None or age_on(request["date_of_birth"], date.today()) >= 18:
            raise HTTPException(409, "Guardian approval is only available for students under 18")
        if request["user_id"] == user["id"]:
            raise HTTPException(422, "You cannot approve your own account")
        await conn.execute(
            "update public.consents set verified_at = now() where id = $1",
            consent_id,
        )
        await conn.execute(
            """insert into public.guardian_links
                 (guardian_user_id, student_user_id, consent_id, relationship)
               values ($1, $2, $3, 'guardian')
               on conflict do nothing""",
            user["id"],
            request["user_id"],
            consent_id,
        )
    return {"approved": True, "student_id": str(request["user_id"])}


@router.get("/school-requests")
async def school_requests(user: dict = Depends(require_guardian)):
    rows = await db.pool().fetch(
        """select sc.id as request_id, sc.requested_at, sc.institution_name, sc.class_name,
                  p.id as student_id, p.full_name as student_name
           from public.school_link_consents sc
           join public.guardian_links gl
             on gl.student_user_id = sc.student_user_id
            and gl.guardian_user_id = $1 and gl.status = 'active'
           join public.profiles p on p.id = sc.student_user_id
           where sc.status = 'pending_guardian'
             and p.date_of_birth is not null
             and p.date_of_birth > current_date - interval '18 years'
           order by sc.requested_at desc""",
        user["id"],
    )
    return [dict(row) for row in rows]


@router.post("/school-requests/{request_id}/approve")
async def approve_school_request(request_id: UUID, user: dict = Depends(require_guardian)):
    # Claim the request once so two guardians cannot create duplicate SAGE links.
    async with db.pool().acquire() as conn, conn.transaction():
        request = await conn.fetchrow(
            """update public.school_link_consents sc
               set status = 'approving'
               where sc.id = $1 and sc.status = 'pending_guardian'
                 and exists (
                   select 1 from public.guardian_links gl
                   where gl.student_user_id = sc.student_user_id
                     and gl.guardian_user_id = $2 and gl.status = 'active'
                 )
               returning sc.id, sc.student_user_id, sc.school_code, sc.class_id, sc.terms_version""",
            request_id, user["id"],
        )
        if request is None:
            raise HTTPException(404, "This school approval request is no longer available")
        student = await conn.fetchrow(
            """select date_of_birth from public.profiles
               where id = $1 for update""",
            request["student_user_id"],
        )
        if student is None or student["date_of_birth"] is None or age_on(student["date_of_birth"], date.today()) >= 18:
            await conn.execute(
                """update public.school_link_consents
                   set status = 'cancelled', decided_at = now()
                   where id = $1""",
                request_id,
            )
            raise HTTPException(409, "Guardian approval is only available for students under 18")

    try:
        import school
        await school.create_link_for_student(
            request["student_user_id"], request["school_code"],
            request["class_id"], request["terms_version"],
        )
    except Exception:
        await db.pool().execute(
            """update public.school_link_consents
               set status = 'pending_guardian'
               where id = $1 and status = 'approving'""",
            request_id,
        )
        raise

    await db.pool().execute(
        """update public.school_link_consents
           set status = 'approved', decided_at = now(), decided_by_guardian_id = $2
           where id = $1 and status = 'approving'""",
        request_id, user["id"],
    )
    return {"approved": True}


@router.post("/school-requests/{request_id}/reject")
async def reject_school_request(request_id: UUID, user: dict = Depends(require_guardian)):
    result = await db.pool().execute(
        """update public.school_link_consents sc
           set status = 'rejected', decided_at = now(), decided_by_guardian_id = $2
           where sc.id = $1 and sc.status = 'pending_guardian'
             and exists (
               select 1 from public.guardian_links gl
               where gl.student_user_id = sc.student_user_id
                 and gl.guardian_user_id = $2 and gl.status = 'active'
             )""",
        request_id, user["id"],
    )
    if result.endswith(" 0"):
        raise HTTPException(404, "This school approval request is no longer available")
    return {"rejected": True}


@router.get("/children")
async def children(user: dict = Depends(require_guardian)):
    rows = await db.pool().fetch(
        """with child_stats as (
             select a.user_id, count(*) filter (where a.submitted_at is not null) as completed_assessments,
                    round(avg(100.0 * a.score / nullif(a.max_score, 0))
                      filter (where a.submitted_at is not null), 1) as average_score,
                    max(a.submitted_at) as last_assessment_at
             from public.attempts a group by a.user_id
           ), balances as (
             select user_id, coalesce(sum(amount), 0) as points
             from public.points_ledger group by user_id
           ), school as (
             select distinct on (user_id) user_id, institution_name, class_name, status
             from public.school_links where status in ('active', 'pending_school')
             order by user_id, id desc
           )
           select p.id as student_id, p.full_name as student_name,
                  coalesce(cs.completed_assessments, 0) as completed_assessments,
                  coalesce(cs.average_score, 0) as average_score,
                  cs.last_assessment_at,
                  coalesce(b.points, 0) as points,
                  s.institution_name as school_name, s.class_name, s.status as school_status
           from public.guardian_links gl
           join public.profiles p on p.id = gl.student_user_id
           left join child_stats cs on cs.user_id = p.id
           left join balances b on b.user_id = p.id
           left join school s on s.user_id = p.id
           where gl.guardian_user_id = $1 and gl.status = 'active'
             and p.date_of_birth is not null
             and p.date_of_birth > current_date - interval '18 years'
           order by p.full_name""",
        user["id"],
    )
    return [dict(row) for row in rows]
