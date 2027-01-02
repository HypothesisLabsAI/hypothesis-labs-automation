"""High-speed vertical Shorts video compiler using Pillow, NumPy, and FFmpeg rawvideo piping."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from audio_engine import WordTiming, generate_ambient_bed

VIDEO_W = 1080
VIDEO_H = 1920
FPS = int(os.getenv("VIDEO_FPS", "30"))
CROSSFADE_S = 0.35
OUTRO_TAIL_S = 1.6  # Brief calm hold after last word for disclaimer readability

ACCENT_RGB: dict[str, tuple[int, int, int]] = {
    "quantum": (0, 229, 255),
    "aerodynamics": (56, 189, 248),
    "mechanical": (251, 191, 36),
    "chemistry": (52, 211, 153),
    "ai": (125, 211, 252),
}


def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for path in paths:
        if os.path.exists(path):
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def _group_words_into_chunks(words: list[WordTiming], max_words: int = 4, max_chars: int = 24) -> list[list[WordTiming]]:
    chunks: list[list[WordTiming]] = []
    current: list[WordTiming] = []
    cur_len = 0
    for w in words:
        wlen = len(w.text)
        should_break = (
            len(current) >= max_words
            or (current and cur_len + 1 + wlen > max_chars)
            or (current and current[-1].text.endswith((".", "?", "!", "—")))
        )
        if should_break:
            chunks.append(current)
            current = []
            cur_len = 0
        current.append(w)
        cur_len += wlen + (1 if len(current) > 1 else 0)
    if current:
        chunks.append(current)
    return chunks


def _prepare_ken_burns_frame(img: Image.Image, progress: float, mode: int) -> Image.Image:
    """Apply smooth alternating Ken Burns zoom + gentle drift."""
    p = max(0.0, min(1.0, progress))
    # Ease in-out slightly
    eased = p * p * (3.0 - 2.0 * p)
    if mode % 2 == 0:
        zoom = 1.0 + 0.11 * eased
        dx = (eased - 0.5) * 0.025
        dy = (0.5 - eased) * 0.02
    else:
        zoom = 1.11 - 0.10 * eased
        dx = (0.5 - eased) * 0.025
        dy = (eased - 0.5) * 0.02

    crop_w = VIDEO_W / zoom
    crop_h = VIDEO_H / zoom
    cx = VIDEO_W * (0.5 + dx)
    cy = VIDEO_H * (0.5 + dy)
    left = max(0.0, min(VIDEO_W - crop_w, cx - crop_w / 2.0))
    top = max(0.0, min(VIDEO_H - crop_h, cy - crop_h / 2.0))
    return img.resize(
        (VIDEO_W, VIDEO_H),
        resample=Image.Resampling.BILINEAR,
        box=(left, top, left + crop_w, top + crop_h),
    )


def _draw_brand_hud(
    frame: Image.Image,
    global_progress: float,
    hook_label: str,
    accent: tuple[int, int, int],
    is_intro: bool,
    is_outro: bool,
    fonts: dict[str, Any],
) -> None:
    overlay = Image.new("RGBA", (VIDEO_W, VIDEO_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Top progress bar
    bar_h = 8
    draw.rectangle([(0, 0), (VIDEO_W, bar_h)], fill=(255, 255, 255, 36))
    draw.rectangle([(0, 0), (int(VIDEO_W * max(0.0, min(1.0, global_progress))), bar_h)], fill=(*accent, 235))

    # Top brand pill
    pill_x, pill_y, pill_w, pill_h = 54, 72, 344, 58
    draw.rounded_rectangle(
        [(pill_x, pill_y), (pill_x + pill_w, pill_y + pill_h)],
        radius=29,
        fill=(8, 12, 24, 185),
        outline=(*accent, 145),
        width=2,
    )
    draw.ellipse([(pill_x + 20, pill_y + 20), (pill_x + 38, pill_y + 38)], fill=(*accent, 255))
    draw.text((pill_x + 54, pill_y + 15), "HYPOTHESIS LABS", font=fonts["brand"], fill=(241, 245, 249, 255))

    # Right badge: Hook label during intro, Speculative label otherwise
    badge_text = (hook_label if is_intro and hook_label else "SPECULATIVE STUDY")[:22]
    bw = int(draw.textlength(badge_text, font=fonts["small"])) + 40
    bx = VIDEO_W - 54 - bw
    draw.rounded_rectangle(
        [(bx, pill_y), (bx + bw, pill_y + pill_h)],
        radius=29,
        fill=(8, 12, 24, 175),
        outline=(255, 255, 255, 70),
        width=1,
    )
    draw.text((bx + 20, pill_y + 17), badge_text, font=fonts["small"], fill=(*accent, 245))

    # Outro disclaimer card near lower edge (below captions)
    if is_outro:
        disc_y = 1520
        draw.rounded_rectangle(
            [(64, disc_y), (VIDEO_W - 64, disc_y + 108)],
            radius=20,
            fill=(6, 10, 20, 215),
            outline=(*accent, 110),
            width=2,
        )
        line1 = "SPECULATIVE DESIGN STUDY • NOT VALIDATED PROOF"
        line2 = "Educational entertainment & theoretical exploration"
        w1 = draw.textlength(line1, font=fonts["disc_bold"])
        w2 = draw.textlength(line2, font=fonts["disc_sub"])
        draw.text(((VIDEO_W - w1) / 2, disc_y + 24), line1, font=fonts["disc_bold"], fill=(*accent, 245))
        draw.text(((VIDEO_W - w2) / 2, disc_y + 62), line2, font=fonts["disc_sub"], fill=(203, 213, 225, 235))

    frame.alpha_composite(overlay)


def _draw_dynamic_captions(
    frame: Image.Image,
    chunks: list[list[WordTiming]],
    scene_time: float,
    accent: tuple[int, int, int],
    fonts: dict[str, Any],
) -> None:
    if not chunks:
        return
    active_chunk = None
    for chunk in chunks:
        if chunk[0].start - 0.12 <= scene_time <= chunk[-1].end + 0.18:
            active_chunk = chunk
            break
    if active_chunk is None:
        return

    caption_font = fonts["caption"]
    words_upper = [w.text.upper() for w in active_chunk]
    measure_draw = ImageDraw.Draw(frame)
    space_w = measure_draw.textlength(" ", font=caption_font)
    word_widths = [measure_draw.textlength(wt, font=caption_font) for wt in words_upper]
    total_w = sum(word_widths) + space_w * max(0, len(words_upper) - 1)

    # Wrap cleanly to 2 lines if wider than safe Shorts width (900px)
    lines: list[tuple[list[WordTiming], list[str], list[float], float]] = []
    if total_w > 880 and len(active_chunk) >= 2:
        split = len(active_chunk) // 2
        for sl in (slice(0, split), slice(split, None)):
            c_sub = active_chunk[sl]
            u_sub = words_upper[sl]
            w_sub = word_widths[sl]
            lines.append((c_sub, u_sub, w_sub, sum(w_sub) + space_w * max(0, len(u_sub) - 1)))
    else:
        lines.append((active_chunk, words_upper, word_widths, total_w))

    overlay = Image.new("RGBA", (VIDEO_W, VIDEO_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    box_w = min(960, max(line[3] for line in lines) + 76)
    line_h = 68
    box_h = len(lines) * line_h + 44
    box_x = (VIDEO_W - box_w) / 2
    box_y = 1325 - box_h / 2  # Safe zone well above YouTube Shorts bottom buttons/title

    draw.rounded_rectangle(
        [(box_x, box_y), (box_x + box_w, box_y + box_h)],
        radius=26,
        fill=(5, 8, 18, 228),
        outline=(255, 255, 255, 62),
        width=2,
    )

    y_cursor = box_y + 20
    for c_sub, u_sub, w_sub, lw in lines:
        x_cursor = (VIDEO_W - lw) / 2
        for w_obj, w_str, ww in zip(c_sub, u_sub, w_sub):
            is_active = w_obj.start - 0.04 <= scene_time <= w_obj.end + 0.06
            # Subtle shadow for crisp legibility
            draw.text((x_cursor + 2, y_cursor + 3), w_str, font=caption_font, fill=(0, 0, 0, 180))
            if is_active:
                draw.rounded_rectangle(
                    [(x_cursor - 8, y_cursor - 2), (x_cursor + ww + 8, y_cursor + 56)],
                    radius=12,
                    fill=(*accent, 52),
                )
                draw.text((x_cursor, y_cursor), w_str, font=caption_font, fill=(*accent, 255))
            else:
                draw.text((x_cursor, y_cursor), w_str, font=caption_font, fill=(248, 250, 252, 245))
            x_cursor += ww + space_w
        y_cursor += line_h

    frame.alpha_composite(overlay)


def _concat_and_mix_audio(
    audio_tracks: list[Path],
    scene_durations: list[float],
    ambient_path: Path,
    mixed_out: Path,
    total_duration: float,
) -> Path:
    """Concatenate per-scene voiceovers and mix with ducked ambient sci-fi bed."""
    concat_list = mixed_out.parent / "voice_concat.txt"
    with open(concat_list, "w", encoding="utf-8") as fh:
        for p in audio_tracks:
            escaped = str(p.resolve()).replace("'", "'\\''")
            fh.write(f"file '{escaped}'\n")

    voice_wav = mixed_out.parent / "voice_full.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", str(concat_list),
            "-af", f"apad=whole_dur={total_duration:.3f}",
            "-ar", "44100", "-ac", "2",
            str(voice_wav),
        ],
        check=True,
        capture_output=True,
    )

    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(voice_wav),
            "-i", str(ambient_path),
            "-filter_complex",
            "[0:a]volume=1.08,alimiter=limit=0.95[v];"
            "[1:a]volume=0.34[m];"
            "[v][m]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[aout]",
            "-map", "[aout]",
            "-c:a", "aac", "-b:a", "192k",
            "-ar", "44100",
            str(mixed_out),
        ],
        check=True,
        capture_output=True,
    )
    return mixed_out


def compile_video(
    scenes: list[dict[str, Any]],
    audio_items: list[dict[str, Any]],
    image_paths: list[Path],
    domain: str,
    hook_label: str,
    work_dir: Path,
    output_path: Path,
) -> float:
    """Compile all scenes into a polished 1080x1920 MP4 Short and return total duration."""
    print("--- STEP 5: Compiling 1080x1920 Short (Ken Burns + Crossfades + Subtitles + Audio) ---")
    accent = ACCENT_RGB.get(domain, ACCENT_RGB["quantum"])
    fonts = {
        "brand": _load_font(25, bold=True),
        "small": _load_font(20, bold=True),
        "caption": _load_font(46, bold=True),
        "disc_bold": _load_font(21, bold=True),
        "disc_sub": _load_font(19, bold=False),
    }

    # Extend last scene slightly for calm closing disclaimer card.
    scene_durations = [float(a["duration"]) for a in audio_items]
    scene_durations[-1] += OUTRO_TAIL_S
    total_duration = sum(scene_durations)

    scene_starts: list[float] = []
    acc = 0.0
    for d in scene_durations:
        scene_starts.append(acc)
        acc += d

    # 1. Generate ambient sci-fi bed & mix audio
    ambient_wav = work_dir / "ambient_bed.wav"
    generate_ambient_bed(total_duration, scene_starts[1:], ambient_wav, domain=domain)
    mixed_audio = work_dir / "mixed_audio.m4a"
    _concat_and_mix_audio(
        [a["audio_path"] for a in audio_items],
        scene_durations,
        ambient_wav,
        mixed_audio,
        total_duration,
    )

    # 2. Load images & chunk captions
    base_images = [Image.open(p).convert("RGB").resize((VIDEO_W, VIDEO_H), Image.Resampling.LANCZOS) for p in image_paths]
    scene_chunks = [_group_words_into_chunks(a["words"]) for a in audio_items]

    # 3. Pipe raw RGB24 frames directly into FFmpeg (write stderr to file to prevent pipe-buffer deadlocks)
    total_frames = int(round(total_duration * FPS))
    ffmpeg_log_path = work_dir / "ffmpeg_encode.log"
    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-loglevel", "warning",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{VIDEO_W}x{VIDEO_H}",
        "-r", str(FPS),
        "-i", "-",
        "-i", str(mixed_audio),
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "22",
        "-pix_fmt", "yuv420p",
        "-c:a", "copy",
        "-shortest",
        "-movflags", "+faststart",
        str(output_path),
    ]

    with open(ffmpeg_log_path, "wb") as ffmpeg_err_file:
        proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=ffmpeg_err_file)
        assert proc.stdin is not None

        n_scenes = len(scenes)
        try:
            for frame_idx in range(total_frames):
                t = frame_idx / FPS
                # Identify active scene
                s_idx = n_scenes - 1
                for i in range(n_scenes):
                    if scene_starts[i] <= t < scene_starts[i] + scene_durations[i]:
                        s_idx = i
                        break

                local_t = t - scene_starts[s_idx]
                local_dur = scene_durations[s_idx]
                progress = local_t / max(0.01, local_dur)

                rgb_frame = _prepare_ken_burns_frame(base_images[s_idx], progress, s_idx)

                # Smooth crossfade from previous scene during start of each scene
                if s_idx > 0 and local_t < CROSSFADE_S:
                    alpha = local_t / CROSSFADE_S
                    prev_rgb = _prepare_ken_burns_frame(base_images[s_idx - 1], 1.0, s_idx - 1)
                    rgb_frame = Image.blend(prev_rgb, rgb_frame, alpha)

                rgba_frame = rgb_frame.convert("RGBA")
                is_intro = s_idx == 0 and local_t < min(local_dur, 4.5)
                is_outro = s_idx == n_scenes - 1 and local_t >= max(0.0, local_dur - 4.2)

                _draw_brand_hud(rgba_frame, t / max(0.01, total_duration), hook_label, accent, is_intro, is_outro, fonts)
                _draw_dynamic_captions(rgba_frame, scene_chunks[s_idx], local_t, accent, fonts)

                proc.stdin.write(rgba_frame.convert("RGB").tobytes())

                if frame_idx > 0 and frame_idx % (FPS * 10) == 0:
                    print(f"  [Render] {frame_idx}/{total_frames} frames ({int(100 * frame_idx / total_frames)}%)", flush=True)

            proc.stdin.close()
        except BrokenPipeError:
            pass

        ret = proc.wait()

    if ret != 0:
        stderr_out = ffmpeg_log_path.read_text(encoding="utf-8", errors="ignore") if ffmpeg_log_path.exists() else ""
        raise RuntimeError(f"FFmpeg video encoding failed (exit {ret}): {stderr_out[-800:]}")

    size_mb = output_path.stat().st_size / (1024 * 1024)
    print(f"  [Render] Complete! {output_path} ({total_duration:.1f}s, {size_mb:.2f} MB, {FPS} fps)")
    return total_duration
