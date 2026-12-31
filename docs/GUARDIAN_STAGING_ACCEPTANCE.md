# KNOVA guardian integration — staging acceptance checklist

Status: **pre-staging; not production approval**. Use synthetic users and learner records only.

## Signed SAGE request contract

- [ ] Set `SAGE_INTEGRATION_URL` to the HTTPS SAGE staging API origin.
- [ ] Set KNOVA `INTEGRATION_SECRET` to the exact same secret as SAGE `SAGE_INTEGRATION_SECRET`; use the secret manager and never commit it.
- [ ] Configure the central identity issuer through `IDENTITY_SUPABASE_URL` and its publishable key.
- [ ] Confirm the two services have synchronized clocks.
- [ ] Confirm KNOVA serializes the JSON body compactly and signs `timestamp.action.body` with HMAC-SHA256.
- [ ] Confirm the guardian results request uses action `knova.guardian.report-cards.list` and path `/guardian-report-cards`.
- [ ] Confirm SAGE enforces a five-minute timestamp window, constant-time signature comparison, verified central email and matching central user ID.

## Guardian portal acceptance

- [ ] Guardian must be authenticated and have a central READS identity.
- [ ] KNOVA synchronizes current verified guardian-child-school links with SAGE before requesting report cards.
- [ ] If synchronization fails, KNOVA returns an unavailable response and does not call SAGE or display stale results.
- [ ] SAGE response contains published report cards and published official term-result snapshots in the `report_cards` collection.
- [ ] UI correctly identifies official term results from `snapshot.official_result` and respects each snapshot's display configuration.
- [ ] Draft, withheld, unlinked, revoked-link and cross-school records never appear.
- [ ] Revoking a school link removes both report cards and official term results on the next fetch.
- [ ] SAGE timeout/unavailability is shown as a safe retry state, not as an empty successful result or cached data.

## Negative and abuse tests

- [ ] Missing central identity is rejected.
- [ ] Invalid, stale, altered-body and wrong-action signatures are rejected by SAGE.
- [ ] Central user ID/email mismatch or unverified email is rejected.
- [ ] Guardian-link synchronization failure prevents the result request.
- [ ] A guardian cannot enumerate another family's records by changing a child or link identifier.
- [ ] Browser requests never receive the integration secret or SAGE service credentials.
- [ ] Logs contain no HMAC secret, signature, full result payload or unnecessary personal data.

## Staging execution record

Record the staging deployment SHA, test date, synthetic test account references, result, and evidence URL for each check. Execute after the SAGE migration upgrade and API are available:

1. Link a synthetic learner to a synthetic guardian and school.
2. Publish one report card and one official term result; create separate draft and withheld records.
3. Open the KNOVA guardian portal and confirm only published records are rendered.
4. Revoke the school link and refresh; confirm all records for that link disappear.
5. Simulate SAGE unavailable and guardian-sync failure; confirm fail-closed behaviour.
6. Exercise invalid signature and stale timestamp requests directly against staging.
7. Confirm audit and application logs are useful without exposing credentials or student records.

## Release boundaries

This checklist does not authorise production deployment or a school pilot. Do not claim live payment processing or SMS delivery from this integration. Proceed only after the SAGE launch-readiness runbook gates, review/merge approvals, staging E2E evidence, operational support and school-specific sign-off are complete.
