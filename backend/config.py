import os

SUPABASE_URL = os.environ["SUPABASE_URL"].rstrip("/")
DATABASE_URL = os.environ["DATABASE_URL"]
ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",") if o.strip()]

# Bump this when the terms or privacy policy change.
POLICY_VERSION = "2026-12"

# School linking talks to SAGE. Both values must be set for it to work.
SAGE_INTEGRATION_URL = os.getenv("SAGE_INTEGRATION_URL", "").rstrip("/")
INTEGRATION_SECRET = os.getenv("INTEGRATION_SECRET", "")

# Central identity authority: the SAGE Supabase Auth issuer.
IDENTITY_SUPABASE_URL = os.getenv("IDENTITY_SUPABASE_URL", "").rstrip("/")
IDENTITY_SUPABASE_PUBLISHABLE_KEY = os.getenv("IDENTITY_SUPABASE_PUBLISHABLE_KEY", "")
