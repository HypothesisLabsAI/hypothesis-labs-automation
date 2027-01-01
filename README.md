# Hypothesis Labs — Automated YouTube Shorts Pipeline

Automated end-to-end YouTube Shorts generator for **Hypothesis Labs** (speculative engineering, theoretical physics, AI, aerodynamics, mechanical design, chemistry, and quantum mechanics).

## Pipeline Overview

1. **Trending Topic Discovery (`topics.py`)**
   Pulls fresh topics across:
   - **arXiv** recent preprints (`quant-ph`, `physics.flu-dyn`, `physics.app-ph`, `cond-mat.mtrl-sci`, `cs.AI`, `cs.RO`, `astro-ph.IM`)
   - **Hacker News** top science/engineering/AI stories
   - **GitHub Trending** daily open-source repositories (with Search API fallback)
   - **Science & Tech RSS** (ScienceDaily, Phys.org, Quanta Magazine, Google News SciTech)
   - **Gemini live Google Search grounding** (`google_search` tool)
   Deduplicates against `topic_history.json` and balances domains over time.

2. **Speculative Script Engine (`script_engine.py`)**
   Uses `google-genai >= 3.8.0` Interactions API with automatic fallback (`gemini-helium` → `gemini-4-hydrogen` → `gemini-3.8-flash` → `gemini-3.5-flash-lite`) and domain-matched offline fallbacks. Produces a 5-scene vertical Short (~45–58s) with speculative qualifiers and honest framing.

3. **Voice + Ambient Audio (`audio_engine.py`)**
   Synthesizes narration via `edge-tts` (`en-US-ChristopherNeural`) with **word-level timestamps** (`boundary="WordBoundary"`) and mixes a procedurally generated, copyright-free sci-fi ambient bed underneath.

4. **Hybrid Visual Engine (`visual_engine.py`)**
   Generates 9:16 frames with **Gemini Nano Banana 3** (`gemini-nano-banana-3` → `gemini-nano-banana-2.1` → `gemini-3.1-flash-lite-image`) when a paid Gemini billing tier is available, and automatically switches to **7 domain-specific procedural sci-fi simulations** (quantum wave interference, CFD airfoil streamlines, neural attention graph, gravity-well orbital sim, molecular lattice, tokamak plasma field, finite-element stress mesh) whenever paid image generation is unavailable or blocked.

5. **Video Compiler (`video_engine.py`)**
   Streams `1080x1920 @ 30fps` frames via Pillow + NumPy straight into FFmpeg (no MoviePy/ImageMagick breakage): alternating Ken Burns zoom/drift, 0.35s crossfades, word-highlighted Shorts captions, top branding pill + progress bar, and closing disclaimer card.

6. **YouTube Uploader (`youtube_uploader.py`)**
   Uploads as **public** (`YOUTUBE_PRIVACY_STATUS=public` by default) with `#Shorts`, Hypothesis Labs disclaimer, source attribution, dynamic tags, and the official `status.containsSyntheticMedia: true` flag.

7. **Randomized Non-Patterned Schedule (`scheduler.py`)**
   Targets **21 uploads per calendar month** using cryptographically seeded, non-uniformly spaced timestamps stored in `schedule_state.json` (plus an extra 20s–12m runtime jitter on scheduled triggers). An hourly lightweight GitHub Actions gate checks if a slot is due, and failures automatically back off 6–14 random hours to avoid spam.

## Required GitHub Secrets

- `GEMINI_API_KEY` — Gemini API key from Google AI Studio (enable billing if you want Nano Banana 3 AI images; otherwise the pipeline uses procedural sci-fi simulations automatically)
- `YOUTUBE_CLIENT_ID` — Google Cloud OAuth 2.0 Client ID (Desktop app)
- `YOUTUBE_CLIENT_SECRET` — Google Cloud OAuth 2.0 Client Secret
- `YOUTUBE_REFRESH_TOKEN` — Refresh token with `youtube.upload` scope

### Fixing `invalid_grant: Bad Request` (Expired YouTube Token)
1. In **Google Cloud Console → APIs & Services → OAuth consent screen**, change Publishing status from **Testing** to **In production** (Testing tokens expire every 7 days).
2. Download your Desktop OAuth client JSON as `client_secrets.json` and run:
   ```bash
   python scripts/get_youtube_token.py
   ```
3. Update the `YOUTUBE_REFRESH_TOKEN` secret in **GitHub → Settings → Secrets and variables → Actions**.

> **Note on Public Uploads:** Google locks YouTube Data API v3 uploads to `private` for unverified API projects until the project completes YouTube API Services verification/audit. The uploader checks the API response and warns if YouTube downgraded `public` to `private`.

## Local Preview (Dry Run)

```bash
python main.py --dry-run
```
Renders `cloud_video.mp4` and `run_metadata.json` without uploading to YouTube. Every GitHub Actions run also saves both files as a downloadable artifact for 14 days.
