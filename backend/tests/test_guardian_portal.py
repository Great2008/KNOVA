import unittest
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
import guardian
from guardian import age_on


class GuardianAgeTests(unittest.TestCase):
    def test_under_eighteen_is_minor(self):
        self.assertEqual(age_on(date(2009, 12, 29), date(2026, 12, 28)), 16)

    def test_turning_eighteen_today_is_adult(self):
        self.assertEqual(age_on(date(2008, 12, 28), date(2026, 12, 28)), 18)

    def test_birthday_not_yet_reached(self):
        self.assertEqual(age_on(date(2008, 12, 29), date(2026, 12, 28)), 17)


class GuardianCollectorSelfServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_guardian_can_list_only_via_signed_sage_integration(self):
        expected = {"collectors": [{"authorization_id": "auth-1", "status": "active"}]}
        response = SimpleNamespace(status_code=200, json=lambda: expected)
        user = {"identity_id": "central-guardian-id", "email": "parent@example.com"}
        with patch("school.sage_post", new=AsyncMock(return_value=response)) as sage_post:
            result = await guardian.guardian_collectors(user)
        self.assertEqual(result, expected)
        sage_post.assert_awaited_once_with(
            "knova.guardian.collectors.list",
            "/guardian-collectors",
            {"central_user_id": "central-guardian-id", "email": "parent@example.com"},
        )

    async def test_guardian_revoke_is_scoped_to_central_identity(self):
        response = SimpleNamespace(
            status_code=200,
            json=lambda: {"revoked": True, "authorization_id": "auth-2"},
        )
        user = {"identity_id": "central-guardian-id", "email": "parent@example.com"}
        with patch("school.sage_post", new=AsyncMock(return_value=response)) as sage_post:
            result = await guardian.revoke_guardian_collector(
                __import__("uuid").UUID("00000000-0000-0000-0000-000000000002"), user
            )
        self.assertTrue(result["revoked"])
        self.assertEqual(
            sage_post.await_args.args,
            (
                "knova.guardian.collector.revoke",
                "/guardian-collector-revoke",
                {
                    "central_user_id": "central-guardian-id",
                    "email": "parent@example.com",
                    "authorization_id": "00000000-0000-0000-0000-000000000002",
                },
            ),
        )

    async def test_guardian_cannot_revoke_unknown_or_other_family_authorisation(self):
        response = SimpleNamespace(status_code=404, json=lambda: {})
        user = {"identity_id": "central-guardian-id", "email": "parent@example.com"}
        with patch("school.sage_post", new=AsyncMock(return_value=response)):
            with self.assertRaises(HTTPException) as raised:
                await guardian.revoke_guardian_collector(
                    __import__("uuid").UUID("00000000-0000-0000-0000-000000000003"), user
                )
        self.assertEqual(raised.exception.status_code, 404)

    async def test_collector_actions_require_central_identity(self):
        with self.assertRaises(HTTPException) as raised:
            await guardian.guardian_collectors({"email": "parent@example.com"})
        self.assertEqual(raised.exception.status_code, 409)



class GuardianReportCardTests(unittest.IsolatedAsyncioTestCase):
    async def test_guardian_report_cards_use_signed_central_sage_identity(self):
        expected = {"report_cards": [{"id": "report-1", "snapshot": {"learner_name": "Child A"}}]}
        response = SimpleNamespace(status_code=200, json=lambda: expected)
        user = {
            "id": "knova-guardian-id",
            "identity_id": "central-guardian-id",
            "email": "Parent@Example.com",
        }
        with patch("guardian.sync_reads_guardian_identity", new=AsyncMock(return_value={"synced": True})) as sync_identity, \
             patch("school.sage_post", new=AsyncMock(return_value=response)) as sage_post:
            result = await guardian.guardian_report_cards(user)
        self.assertEqual(result, expected)
        sync_identity.assert_awaited_once_with(user)
        sage_post.assert_awaited_once_with(
            "knova.guardian.report-cards.list",
            "/guardian-report-cards",
            {
                "central_user_id": "central-guardian-id",
                "email": "parent@example.com",
            },
        )

    async def test_guardian_report_cards_require_central_identity(self):
        with self.assertRaises(HTTPException) as raised:
            await guardian.guardian_report_cards({"email": "parent@example.com"})
        self.assertEqual(raised.exception.status_code, 409)


    async def test_report_cards_fail_closed_when_guardian_link_sync_fails(self):
        user = {
            "identity_id": "central-guardian-id",
            "email": "parent@example.com",
        }
        with patch("guardian.sync_reads_guardian_identity", new=AsyncMock(return_value=None)), \
             patch("school.sage_post", new=AsyncMock()) as sage_post:
            with self.assertRaises(HTTPException) as raised:
                await guardian.guardian_report_cards(user)
        self.assertEqual(raised.exception.status_code, 503)
        sage_post.assert_not_awaited()

    async def test_sage_unavailable_does_not_return_stale_report_cards(self):
        response = SimpleNamespace(status_code=503, json=lambda: {})
        user = {
            "identity_id": "central-guardian-id",
            "email": "parent@example.com",
        }
        with patch("guardian.sync_reads_guardian_identity", new=AsyncMock(return_value={"synced": True})), \
             patch("school.sage_post", new=AsyncMock(return_value=response)):
            with self.assertRaises(HTTPException) as raised:
                await guardian.guardian_report_cards(user)
        self.assertEqual(raised.exception.status_code, 503)

if __name__ == "__main__":
    unittest.main()
