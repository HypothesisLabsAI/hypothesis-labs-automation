"""YouTube Data API v3 Shorts uploader with channel branding, disclaimer, and OAuth diagnostics."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

CHANNEL_DISCLAIMER = (
    "Disclaimer: The designs, architectures, and research presented on Hypothesis Labs "
    "represent speculative design studies and theoretical explorations. Our videos are created "
    "for educational entertainment, scientific curiosity, and creative fiction. They do not "
    "represent commercial products, official corporate announcements, or validated physical proofs."
)

CHANNEL_INTRO = (
    "Welcome to Hypothesis Labs, the ultimate digital proving ground for speculative engineering, "
    "theoretical physics, and future technology."
)

DEFAULT_TAGS = [
    "Shorts",
    "HypothesisLabs",
    "SpeculativeEngineering",
    "TheoreticalPhysics",
    "FutureTech",
    "ArtificialIntelligence",
    "QuantumMechanics",
    "Aerodynamics",
    "ScienceShorts",
]


def _build_title(raw_title: str) -> str:
    title = " ".join(raw_title.strip().split())
    if "#shorts" not in title.lower():
        if len(title) <= 91:
            title = f"{title} #Shorts"
        else:
            title = f"{title[:91].rstrip()} #Shorts"
    return title[:100]


def _build_description(
    script_data: dict[str, Any],
    topic: dict[str, Any],
) -> str:
    narration = "\n\n".join(s["narration"] for s in script_data.get("scenes", []) if s.get("narration"))
    summary = (script_data.get("description_summary") or topic.get("summary") or "").strip()
    source_name = (topic.get("source_name") or "Trending Research").strip()
    source_url = (topic.get("url") or "").strip()
    domain = (script_data.get("domain") or topic.get("domain") or "science").strip()

    source_block = f"Inspired by ({source_name}): {topic.get('title', '')}"
    if source_url:
        source_block += f"\n{source_url}"

    hashtags = [
        "#Shorts",
        "#HypothesisLabs",
        "#SpeculativeEngineering",
        f"#{domain.replace('_', '').capitalize()}Tech",
        "#FutureTechnology",
        "#TheoreticalPhysics",
    ]

    parts = [
        CHANNEL_DISCLAIMER,
        summary,
        source_block,
        "--- Full Narration ---\n" + narration,
        CHANNEL_INTRO,
        "What engineering bottleneck would hit this concept first? Drop your hypothesis below!",
        " ".join(dict.fromkeys(hashtags)),
    ]
    description = "\n\n".join(p for p in parts if p)
    return description[:4900]


def _build_tags(script_data: dict[str, Any]) -> list[str]:
    merged: list[str] = []
    seen: set[str] = set()
    for tag in list(script_data.get("tags") or []) + DEFAULT_TAGS:
        clean = str(tag).strip().lstrip("#")[:30]
        if not clean:
            continue
        key = clean.lower()
        if key not in seen:
            seen.add(key)
            merged.append(clean)
        if len(merged) >= 20:
            break
    return merged


def upload_to_youtube(
    video_path: str | Path,
    script_data: dict[str, Any],
    topic: dict[str, Any],
    privacy_status: str | None = None,
) -> dict[str, Any]:
    """Upload a vertical Short to YouTube and return upload metadata."""
    print("--- STEP 6: Publishing to YouTube ---")
    missing = [
        name
        for name in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")
        if not os.environ.get(name)
    ]
    if missing:
        raise RuntimeError(
            f"Missing required YouTube OAuth environment variable(s): {', '.join(missing)}. "
            "Set them in GitHub repository Secrets before uploading."
        )

    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    requested_privacy = (privacy_status or os.getenv("YOUTUBE_PRIVACY_STATUS") or "public").strip().lower()
    if requested_privacy not in {"public", "unlisted", "private"}:
        requested_privacy = "public"

    creds = Credentials(
        token=None,
        refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"].strip(),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_CLIENT_ID"].strip(),
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"].strip(),
    )

    try:
        creds.refresh(Request())
    except RefreshError as exc:
        raise RuntimeError(
            "YouTube OAuth refresh failed (invalid_grant / expired or revoked token). "
            "Fix: (1) In Google Cloud Console -> OAuth consent screen, switch publishing status "
            "from 'Testing' to 'In production' so refresh tokens don't expire every 7 days. "
            "(2) Run `python scripts/get_youtube_token.py` locally to mint a new refresh token. "
            "(3) Update the `YOUTUBE_REFRESH_TOKEN` GitHub Actions secret. "
            f"Underlying error: {exc}"
        ) from exc

    youtube = build("youtube", "v3", credentials=creds)

    title = _build_title(script_data.get("title") or "Speculative Engineering Hypothesis")
    description = _build_description(script_data, topic)
    tags = _build_tags(script_data)

    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags,
            "categoryId": "28",  # Science & Technology
            "defaultLanguage": "en",
            "defaultAudioLanguage": "en",
        },
        "status": {
            "privacyStatus": requested_privacy,
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": True,  # Official YouTube Data API v3 AI disclosure field
        },
    }

    media = MediaFileUpload(str(video_path), mimetype="video/mp4", chunksize=4 * 1024 * 1024, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"  [YouTube] Uploading... {int(status.progress() * 100)}%")

    video_id = response.get("id", "")
    actual_privacy = response.get("status", {}).get("privacyStatus", requested_privacy)
    video_url = f"https://youtube.com/shorts/{video_id}" if video_id else ""
    print(f"  [YouTube] Uploaded! Video ID: {video_id} | Privacy: {actual_privacy} | URL: {video_url}")

    if requested_privacy == "public" and actual_privacy != "public":
        print(
            "  [YouTube Warning] Requested 'public' upload, but YouTube set privacyStatus="
            f"'{actual_privacy}'. Note: unverified Google Cloud OAuth API projects are locked "
            "to private uploads until audited by Google YouTube API Services."
        )

    return {
        "video_id": video_id,
        "url": video_url,
        "title": title,
        "requested_privacy": requested_privacy,
        "actual_privacy": actual_privacy,
    }
