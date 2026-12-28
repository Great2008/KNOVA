# Shared SAGE–KNOVA identity

SAGE Supabase Auth is the single credential authority. KNOVA authenticates against the SAGE Auth project; KNOVA keeps its own profiles, guardian relationships, learning history, points and school links.

## Existing users

- A SAGE user signs in to KNOVA with the same email and password. On first verified sign-in, KNOVA links the SAGE subject to the existing KNOVA profile by matching the verified email. The identity_links table preserves the existing KNOVA profile ID and all academic records.
- A legacy KNOVA-only user chooses **Connect it to SAGE**, signs in with their existing KNOVA credentials, and receives a SAGE password setup email. They may choose their old password during the reset. The old password is never sent to SAGE or stored by KNOVA.
- If a SAGE account already exists for the email, the user signs in with that SAGE account; KNOVA links the existing profile after the verified sign-in.
- New KNOVA registrations create the identity in SAGE Auth. The SAGE before-user-created hook continues enforcing cross-platform email exclusion.

## Production configuration

### KNOVA frontend (Vercel project knova, Production)

- VITE_IDENTITY_SUPABASE_URL=https://qbikwqtbihzfuuziejwb.supabase.co
- VITE_IDENTITY_SUPABASE_PUBLISHABLE_KEY=<SAGE publishable key>

The existing VITE_SUPABASE_URL, VITE_SUPABASE_PUBLISHABLE_KEY, and VITE_API_URL remain in place. The local KNOVA Auth client is retained only for legacy-account migration.

### KNOVA backend (Railway service Backend, Production)

- IDENTITY_SUPABASE_URL=https://qbikwqtbihzfuuziejwb.supabase.co
- IDENTITY_SUPABASE_PUBLISHABLE_KEY=<SAGE publishable key>

Keep the existing SAGE_INTEGRATION_URL (the base URL ending in /api/v1/integration) and INTEGRATION_SECRET. The integration secret must continue matching SAGE_INTEGRATION_SECRET in SAGE.

### SAGE API (Vercel project sage-ai-api, Production)

- SUPABASE_SECRET_KEY=<SAGE secret key> — server-side only; never expose this to a browser.
- SUPABASE_PUBLISHABLE_KEY=<SAGE publishable key>
- SAGE_FRONTEND_URL=https://sage-ai-platform.ccgworld.org

Keep the existing SUPABASE_URL and SAGE_INTEGRATION_SECRET.

### SAGE Supabase Auth URL configuration

Add these exact redirect URLs to Authentication → URL Configuration → Redirect URLs:

- https://knova.ccgworld.org
- https://sage-ai-platform.ccgworld.org/reset-password

The migration recovery flow uses the second URL. KNOVA signup confirmation uses the first.

## Role and data boundaries

SAGE and KNOVA roles remain independent. KNOVA student profiles are provisioned as SAGE students where no SAGE profile exists. KNOVA guardian/admin roles remain KNOVA-specific; no staff/admin privileges are copied from user metadata.

The legacy KNOVA Auth records are retained during the migration period. The new identity_links table maps central SAGE Auth IDs to existing KNOVA profile IDs; no academic records or profile IDs are rewritten.

## Rollout sequence

1. Merge and deploy both code changes with the central identity environment variables set.
2. Apply 20261229090000_shared_sage_identity.sql to KNOVA production.
3. Verify a SAGE account can sign in to KNOVA and retains its KNOVA profile.
4. Verify a legacy KNOVA account can migrate, receive the password setup email, and sign in with its shared password.
5. Verify a new KNOVA registration creates one SAGE Auth identity and works on both platforms.
6. Only after these checks should legacy KNOVA-only sign-in be retired.
