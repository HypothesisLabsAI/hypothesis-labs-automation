"""Hypothesis Labs automated YouTube Shorts factory pipeline."""

from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from audio_engine import synthesize_scene_audio
from scheduler import mark_completed, mark_failed
from script_engine import DEFAULT_TEXT_MODELS, generate_script
from topics import pick_trending_topic, record_topic
from video_engine import compile_video
from visual_engine import generate_scene_visuals
from youtube_uploader import upload_to_youtube

VIDEO_PATH = Path("cloud_video.mp4")
METADATA_PATH = Path("run_metadata.json")
WORK_DIR = Path("temp_build")


def _write_step_summary(meta: dict[str, Any]) -> None:
    summary_path = os.getenv("GITHUB_STEP_SUMMARY")
    if not summary_path:
        return
    topic = meta.get("topic", {})
    upload = meta.get("upload") or {}
    lines = [
        "## Hypothesis Labs — Shorts Pipeline Summary",
        "",
        f"- **Status:** {meta.get('status')}",
        f"- **Title:** {meta.get('video_title', 'N/A')}",
        f"- **Domain:** `{meta.get('domain', 'N/A')}`",
        f"- **Trending Source:** {topic.get('source_name', 'N/A')} — {topic.get('title', 'N/A')}",
    ]
    if topic.get("url"):
        lines.append(f"- **Source URL:** {topic['url']}")
    lines += [
        f"- **Script Model:** `{meta.get('script_model', 'N/A')}`",
        f"- **Visual Backend:** `{meta.get('visual_backend', 'N/A')}`",
        f"- **Duration:** {meta.get('duration_seconds', 0):.1f}s",
    ]
    if upload.get("url"):
        lines.append(f"- **YouTube URL:** {upload['url']} (`{upload.get('actual_privacy')}`)")
    if meta.get("error"):
        lines += ["", "### Error Details", f"```text\n{meta['error']}\n```"]
    with open(summary_path, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def run_pipeline(dry_run: bool = False, scheduled_jitter: bool = False) -> None:
    start_ts = datetime.now(timezone.utc).isoformat()
    meta: dict[str, Any] = {
        "started_at": start_ts,
        "dry_run": dry_run,
        "status": "running",
    }

    if scheduled_jitter and not dry_run:
        # Random extra 0-12 minute delay so final upload time never aligns with cron minute.
        delay_s = random.SystemRandom().randint(20, 720)
        print(f"[Scheduler] Applying organic upload jitter: sleeping {delay_s}s...")
        time.sleep(delay_s)

    if WORK_DIR.exists():
        shutil.rmtree(WORK_DIR, ignore_errors=True)
    WORK_DIR.mkdir(parents=True, exist_ok=True)

    api_key = os.environ.get("GEMINI_API_KEY")
    text_models = [
        m.strip()
        for m in os.getenv("GEMINI_TEXT_MODELS", ",".join(DEFAULT_TEXT_MODELS)).split(",")
        if m.strip()
    ]

    try:
        # Step 1: Discover random trending topic across all 4 sources
        topic = pick_trending_topic(api_key=api_key, text_models=text_models)
        meta["topic"] = topic.to_dict()

        # Step 2: Generate structured speculative Shorts script
        script_data, script_model = generate_script(topic=topic, api_key=api_key, text_models=text_models)
        meta["video_title"] = script_data["title"]
        meta["domain"] = script_data["domain"]
        meta["script_model"] = script_model
        meta["script"] = script_data

        # Step 3: Voice synthesis + word-level timestamps
        audio_items = synthesize_scene_audio(script_data["scenes"], WORK_DIR)

        # Step 4: Hybrid visuals (Nano Banana 3 + procedural sci-fi simulations)
        image_paths, visual_backend = generate_scene_visuals(
            scenes=script_data["scenes"],
            domain=script_data["domain"],
            api_key=api_key,
            work_dir=WORK_DIR,
        )
        meta["visual_backend"] = visual_backend

        # Step 5: Compile polished 1080x1920 Short
        duration = compile_video(
            scenes=script_data["scenes"],
            audio_items=audio_items,
            image_paths=image_paths,
            domain=script_data["domain"],
            hook_label=script_data.get("hook_label", ""),
            work_dir=WORK_DIR,
            output_path=VIDEO_PATH,
        )
        meta["duration_seconds"] = round(duration, 2)

        if dry_run:
            meta["status"] = "dry_run_success"
            print(f"\nDry run complete! Preview video saved to {VIDEO_PATH}")
        else:
            # Step 6: Upload to YouTube as Public (configurable via YOUTUBE_PRIVACY_STATUS)
            upload_info = upload_to_youtube(
                video_path=VIDEO_PATH,
                script_data=script_data,
                topic=topic.to_dict(),
            )
            meta["upload"] = upload_info
            meta["status"] = "published"

            # Record history & advance randomized schedule only after confirmed upload
            record_topic(
                topic=topic,
                video_title=upload_info["title"],
                video_id=upload_info["video_id"],
                privacy_status=upload_info["actual_privacy"],
            )
            if os.getenv("UPDATE_SCHEDULE_STATE", "true").lower() == "true":
                state = mark_completed()
                print(
                    f"  [Scheduler] Recorded upload {len(state['completed_uploads'])}/"
                    f"{state['target_uploads']} for {state['month']}."
                )
            print(f"\nSuccess! Published: {upload_info['url']}")

    except Exception as exc:
        meta["status"] = "failed"
        meta["error"] = str(exc)
        print(f"\nPipeline failed: {exc}")
        if not dry_run and os.getenv("UPDATE_SCHEDULE_STATE", "true").lower() == "true":
            state = mark_failed()
            print(f"  [Scheduler] Failure backoff applied; next retry slot: {state['planned_runs'][0]}")
        raise
    finally:
        meta["finished_at"] = datetime.now(timezone.utc).isoformat()
        METADATA_PATH.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        _write_step_summary(meta)
        shutil.rmtree(WORK_DIR, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Hypothesis Labs Shorts automation pipeline")
    parser.add_argument("--dry-run", action="store_true", help="Render video locally without uploading to YouTube")
    parser.add_argument(
        "--scheduled-jitter",
        action="store_true",
        help="Add random pre-run delay so scheduled upload timestamps never match cron minute",
    )
    args = parser.parse_args()
    try:
        run_pipeline(dry_run=args.dry_run, scheduled_jitter=args.scheduled_jitter)
    except Exception:
        sys.exit(1)


if __name__ == "__main__":
    main()
