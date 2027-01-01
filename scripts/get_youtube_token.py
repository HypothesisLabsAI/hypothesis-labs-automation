"""Helper script to mint a fresh YouTube Data API v3 OAuth refresh token locally.

Usage:
    1. In Google Cloud Console -> APIs & Services -> OAuth consent screen:
       Set Publishing status to "In production" (otherwise refresh tokens expire every 7 days).
    2. Create/download an OAuth 2.0 Client ID (type: Desktop app) as `client_secrets.json`.
    3. Run:
           python scripts/get_youtube_token.py
    4. Copy the printed YOUTUBE_REFRESH_TOKEN into:
       GitHub repo -> Settings -> Secrets and variables -> Actions -> YOUTUBE_REFRESH_TOKEN
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def main() -> None:
    secrets_path = Path(sys.argv[1] if len(sys.argv) > 1 else "client_secrets.json")
    if not secrets_path.exists():
        print(f"ERROR: Could not find {secrets_path}")
        print("Download your Desktop OAuth client JSON from Google Cloud Console and save it as client_secrets.json")
        sys.exit(1)

    flow = InstalledAppFlow.from_client_secrets_file(str(secrets_path), SCOPES)
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")

    print("\n=== Copy these values into GitHub Actions Secrets ===")
    print(f"YOUTUBE_CLIENT_ID={creds.client_id}")
    print(f"YOUTUBE_CLIENT_SECRET={creds.client_secret}")
    print(f"YOUTUBE_REFRESH_TOKEN={creds.refresh_token}")
    print("=====================================================\n")
    if not creds.refresh_token:
        print("WARNING: No refresh_token returned. Revoke prior app access at myaccount.google.com/permissions and rerun.")


if __name__ == "__main__":
    os.environ.setdefault("OAUTHLIB_INSECURE_TRANSPORT", "1")
    main()
