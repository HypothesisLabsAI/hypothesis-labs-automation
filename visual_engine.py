"""Hybrid visual generator: Gemini Nano Banana 3 with procedural sci-fi simulations fallback."""

from __future__ import annotations

import base64
import hashlib
import io
import math
import os
import time
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

TARGET_W = 1080
TARGET_H = 1920

DEFAULT_IMAGE_MODELS = [
    "gemini-nano-banana-3",
    "gemini-nano-banana-2.1",
    "gemini-3.1-flash-lite-image",
]

# Domain color palettes: (bg, primary_glow, secondary_glow, accent)
PALETTES: dict[str, tuple[tuple[int, int, int], str, str, str]] = {
    "quantum": ((6, 10, 22), "#00e5ff", "#7c4dff", "#64ffda"),
    "aerodynamics": ((7, 12, 22), "#38bdf8", "#f97316", "#e0f2fe"),
    "mechanical": ((10, 12, 18), "#f59e0b", "#38bdf8", "#fde68a"),
    "chemistry": ((6, 14, 18), "#10b981", "#22d3ee", "#a7f3d0"),
    "ai": ((8, 9, 24), "#818cf8", "#00e5ff", "#f472b6"),
}

DIAGRAM_TYPES = (
    "quantum_wave",
    "airfoil_flow",
    "neural_graph",
    "orbital_sim",
    "molecular_lattice",
    "plasma_field",
    "stress_mesh",
)

DOMAIN_DEFAULT_DIAGRAMS: dict[str, list[str]] = {
    "quantum": ["quantum_wave", "plasma_field", "orbital_sim", "molecular_lattice"],
    "aerodynamics": ["airfoil_flow", "orbital_sim", "plasma_field", "stress_mesh"],
    "mechanical": ["stress_mesh", "airfoil_flow", "molecular_lattice", "orbital_sim"],
    "chemistry": ["molecular_lattice", "quantum_wave", "plasma_field", "stress_mesh"],
    "ai": ["neural_graph", "quantum_wave", "stress_mesh", "molecular_lattice"],
}


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def _normalize_to_portrait_png(image_bytes: bytes, output_path: Path) -> None:
    """Decode any image format, center-crop/scale to exact 1080x1920, and save as PNG."""
    with Image.open(io.BytesIO(image_bytes)) as img:
        rgb = img.convert("RGB")
        fitted = ImageOps.fit(rgb, (TARGET_W, TARGET_H), method=Image.Resampling.LANCZOS)
        # Subtle bottom gradient vignette so white/cyan captions always pop cleanly.
        overlay = Image.new("RGBA", (TARGET_W, TARGET_H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        for y in range(int(TARGET_H * 0.58), TARGET_H):
            t = (y - TARGET_H * 0.58) / (TARGET_H * 0.42)
            alpha = int(min(185, 185 * (t ** 1.35)))
            draw.line([(0, y), (TARGET_W, y)], fill=(4, 7, 15, alpha))
        composited = Image.alpha_composite(fitted.convert("RGBA"), overlay).convert("RGB")
        composited.save(output_path, format="PNG", optimize=True)


def _seed_from_text(text: str) -> int:
    return int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:8], 16)


def _fig_to_rgb_image(fig: plt.Figure) -> Image.Image:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=120, facecolor=fig.get_facecolor(), bbox_inches=None, pad_inches=0)
    plt.close(fig)
    buf.seek(0)
    with Image.open(buf) as im:
        return im.convert("RGB").resize((TARGET_W, TARGET_H), Image.Resampling.LANCZOS)


def _make_figure(bg_rgb: tuple[int, int, int]) -> tuple[plt.Figure, plt.Axes]:
    bg_hex = f"#{bg_rgb[0]:02x}{bg_rgb[1]:02x}{bg_rgb[2]:02x}"
    fig = plt.figure(figsize=(TARGET_W / 120, TARGET_H / 120), dpi=120, facecolor=bg_hex)
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0], facecolor=bg_hex)
    ax.set_axis_off()
    return fig, ax


def _draw_background_grid(ax: plt.Axes, color: str, alpha: float = 0.09) -> None:
    ax.set_xlim(0, 9)
    ax.set_ylim(0, 16)
    for x in np.linspace(0, 9, 19):
        ax.plot([x, x], [0, 16], color=color, linewidth=0.5, alpha=alpha)
    for y in np.linspace(0, 16, 33):
        ax.plot([0, 9], [y, y], color=color, linewidth=0.5, alpha=alpha)


def _dark_cmap(bg_rgb: tuple[int, int, int], mid_hex: str, hi_hex: str):
    from matplotlib.colors import LinearSegmentedColormap
    bg_hex = f"#{bg_rgb[0]:02x}{bg_rgb[1]:02x}{bg_rgb[2]:02x}"
    return LinearSegmentedColormap.from_list("hl_dark", [bg_hex, bg_hex, mid_hex, hi_hex], N=256)


def _render_quantum_wave(rng: np.random.Generator, palette: tuple) -> Image.Image:
    bg, c1, c2, c3 = palette
    fig, ax = _make_figure(bg)
    _draw_background_grid(ax, c1, alpha=0.07)

    x = np.linspace(-3.6, 3.6, 280)
    y = np.linspace(-3.8, 3.8, 300)
    xx, yy = np.meshgrid(x, y)
    s1 = (rng.uniform(-1.4, -0.5), rng.uniform(-0.8, 0.8))
    s2 = (rng.uniform(0.5, 1.4), rng.uniform(-0.8, 0.8))
    k = rng.uniform(5.0, 7.2)
    r1 = np.sqrt((xx - s1[0]) ** 2 + (yy - s1[1]) ** 2 + 0.18)
    r2 = np.sqrt((xx - s2[0]) ** 2 + (yy - s2[1]) ** 2 + 0.18)
    psi = np.cos(k * r1) / np.sqrt(r1) + np.cos(k * r2) / np.sqrt(r2)
    env = np.exp(-((xx / 2.35) ** 2 + (yy / 2.65) ** 2))
    prob = np.clip((psi ** 2) * env, 0.0, None)
    prob = prob / (prob.max() + 1e-6)

    cmap = _dark_cmap(bg, c2, c1)
    ax.contourf(xx + 4.5, yy + 9.0, prob, levels=np.linspace(0.08, 1.0, 26), cmap=cmap, alpha=0.92, extend="min")
    ax.contour(xx + 4.5, yy + 9.0, psi * env, levels=12, colors=[c1, c3], linewidths=0.75, alpha=0.38)

    # Orbital rings + coherence nodes
    for rad, ang in [(2.4, 18), (3.1, -24), (1.7, 52)]:
        t = np.linspace(0, 2 * math.pi, 240)
        ex = rad * np.cos(t)
        ey = rad * 0.36 * np.sin(t)
        ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        rx = ex * ca - ey * sa + 4.5
        ry = ex * sa + ey * ca + 9.0
        ax.plot(rx, ry, color=c3, linewidth=1.6, alpha=0.52)

    ax.scatter([s1[0] + 4.5, s2[0] + 4.5], [s1[1] + 9.0, s2[1] + 9.0], s=300, color=c3, alpha=0.25)
    ax.scatter([s1[0] + 4.5, s2[0] + 4.5], [s1[1] + 9.0, s2[1] + 9.0], s=58, color="#ffffff", zorder=6)

    # Bottom waveform trace tucked cleanly below caption pill
    tx = np.linspace(1.1, 7.9, 400)
    ty = 2.6 + 0.42 * np.sin(tx * 4.5) * np.exp(-((tx - 4.5) ** 2) / 4.2)
    ax.plot(tx, ty, color=c1, linewidth=2.0, alpha=0.82)
    ax.fill_between(tx, 2.6, ty, color=c2, alpha=0.22)
    return _fig_to_rgb_image(fig)


def _render_airfoil_flow(rng: np.random.Generator, palette: tuple) -> Image.Image:
    bg, c1, c2, c3 = palette
    fig, ax = _make_figure(bg)
    _draw_background_grid(ax, c1, alpha=0.08)

    x = np.linspace(0.6, 8.4, 240)
    y = np.linspace(5.2, 12.8, 260)
    xx, yy = np.meshgrid(x, y)
    cy = 9.0
    cx = 4.2
    aoa = rng.uniform(-0.18, 0.22)
    dx = xx - cx
    dy = (yy - cy) - np.tan(aoa) * dx
    env = np.exp(-((dx / 3.4) ** 2 + (dy / 3.1) ** 2))
    r2 = (dx / 1.5) ** 2 + (dy / 0.55) ** 2 + 0.25
    speed = env * (1.0 + 0.9 * np.exp(-((dx + 0.2) ** 2 + (dy - 0.55) ** 2) / 1.8) - 0.45 * np.exp(-(dx ** 2 + dy ** 2) / 1.1))
    psi = dy * (1.0 - 0.9 / r2) + 0.35 * np.log(r2) * (dy / (np.abs(dy) + 0.8))

    cmap = _dark_cmap(bg, c1, c2)
    ax.contourf(xx, yy, speed / (speed.max() + 1e-6), levels=np.linspace(0.15, 1.0, 26), cmap=cmap, alpha=0.68)
    ax.contour(xx, yy, psi, levels=28, colors=[c1], linewidths=1.15, alpha=0.58)

    # Oblique shockwave cone
    shock_x = np.linspace(2.6, 8.3, 120)
    for sign in (1, -1):
        shock_y = cy + sign * (0.48 * (shock_x - 2.55) ** 1.06)
        ax.plot(shock_x, shock_y, color=c2, linewidth=2.2, linestyle="--", alpha=0.72)

    # Airfoil silhouette
    t = np.linspace(0, 1, 140)
    chord = 3.2
    yt = 0.22 * chord * (0.2969 * np.sqrt(t) - 0.1260 * t - 0.3516 * t**2 + 0.2843 * t**3 - 0.1015 * t**4)
    ax_x = np.concatenate([t * chord, (t[::-1]) * chord]) - 1.4 + cx
    ax_y = np.concatenate([yt, -yt[::-1]]) + cy
    rx = cx + (ax_x - cx) * math.cos(aoa) - (ax_y - cy) * math.sin(aoa)
    ry = cy + (ax_x - cx) * math.sin(aoa) + (ax_y - cy) * math.cos(aoa)
    ax.fill(rx, ry, color="#0d172a", edgecolor=c3, linewidth=2.5, zorder=5)

    px = np.linspace(1.1, 7.9, 220)
    py = 2.6 + 0.55 * np.exp(-((px - 3.6) ** 2) / 0.7) - 0.25 * np.exp(-((px - 5.4) ** 2) / 1.3)
    ax.plot(px, py, color=c2, linewidth=2.0, alpha=0.85)
    return _fig_to_rgb_image(fig)


def _render_neural_graph(rng: np.random.Generator, palette: tuple) -> Image.Image:
    bg, c1, c2, c3 = palette
    fig, ax = _make_figure(bg)
    _draw_background_grid(ax, c1, alpha=0.06)

    layer_sizes = [5, 8, 10, 8, 6, 4]
    xs = np.linspace(1.25, 7.75, len(layer_sizes))
    nodes: list[list[tuple[float, float]]] = []
    for lx, count in zip(xs, layer_sizes):
        ys = np.linspace(6.2, 12.2, count) + rng.uniform(-0.16, 0.16, count)
        nodes.append([(float(lx), float(y)) for y in ys])

    segments = []
    colors = []
    widths = []
    for li in range(len(nodes) - 1):
        for p1 in nodes[li]:
            for p2 in nodes[li + 1]:
                w = float(rng.random())
                if w > 0.42:
                    segments.append([p1, p2])
                    colors.append(c2 if w > 0.80 else c1)
                    widths.append(0.6 + 1.8 * (w ** 2))
    lc = LineCollection(segments, colors=colors, linewidths=widths, alpha=0.45)
    ax.add_collection(lc)

    # Glowing node cores
    for layer in nodes:
        px = [p[0] for p in layer]
        py = [p[1] for p in layer]
        act = rng.uniform(0.35, 1.0, len(layer))
        ax.scatter(px, py, s=420 * act, color=c2, alpha=0.20, zorder=4)
        ax.scatter(px, py, s=110 * act, color=c1, alpha=0.9, zorder=5)
        ax.scatter(px, py, s=26, color="#ffffff", zorder=6)

    lx = np.linspace(1.1, 7.9, 200)
    ly = 2.4 + 0.85 * np.exp(-0.55 * (lx - 1.1)) + 0.06 * np.sin(lx * 6.0)
    ax.plot(lx, ly, color=c3, linewidth=2.2, alpha=0.82)
    ax.fill_between(lx, 2.1, ly, color=c3, alpha=0.14)
    return _fig_to_rgb_image(fig)


def _render_orbital_sim(rng: np.random.Generator, palette: tuple) -> Image.Image:
    bg, c1, c2, c3 = palette
    fig, ax = _make_figure(bg)
    _draw_background_grid(ax, c1, alpha=0.05)

    sx = rng.uniform(0.4, 8.6, 150)
    sy = rng.uniform(1.0, 15.0, 150)
    ax.scatter(sx, sy, s=rng.uniform(2, 18, 150), color="#e2e8f0", alpha=rng.uniform(0.15, 0.72, 150))

    cx, cy = 4.5, 9.0
    xg = np.linspace(0.7, 8.3, 180)
    yg = np.linspace(5.2, 12.8, 180)
    xx, yy = np.meshgrid(xg, yg)
    rr = np.sqrt((xx - cx) ** 2 + ((yy - cy) * 1.12) ** 2 + 0.25)
    pot = np.exp(-(rr ** 2) / 5.5)
    cmap = _dark_cmap(bg, c2, c1)
    ax.contourf(xx, yy, pot, levels=np.linspace(0.08, 1.0, 24), cmap=cmap, alpha=0.72)
    ax.contour(xx, yy, pot, levels=14, colors=[c1], linewidths=0.75, alpha=0.45)

    t = np.linspace(0, 2 * math.pi, 320)
    for a, b, rot, col, ls in [
        (1.5, 1.25, 12, c1, "-"),
        (2.5, 1.85, -22, c3, "--"),
        (3.3, 2.55, 34, c2, "-."),
    ]:
        ca, sa = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        ex = a * np.cos(t)
        ey = b * np.sin(t)
        ox = cx + ex * ca - ey * sa
        oy = cy + ex * sa + ey * ca
        ax.plot(ox, oy, color=col, linewidth=1.8, linestyle=ls, alpha=0.82)
        node_idx = int(rng.integers(0, len(t)))
        ax.scatter([ox[node_idx]], [oy[node_idx]], s=240, color=col, alpha=0.25)
        ax.scatter([ox[node_idx]], [oy[node_idx]], s=52, color="#ffffff", zorder=6)

    ax.scatter([cx], [cy], s=2600, color=c2, alpha=0.18, zorder=4)
    ax.scatter([cx], [cy], s=920, color=c1, alpha=0.45, zorder=5)
    ax.scatter([cx], [cy], s=280, color="#ffffff", zorder=6)
    return _fig_to_rgb_image(fig)


def _render_molecular_lattice(rng: np.random.Generator, palette: tuple) -> Image.Image:
    bg, c1, c2, c3 = palette
    fig, ax = _make_figure(bg)
    _draw_background_grid(ax, c1, alpha=0.06)

    dx = 0.88
    dy = dx * math.sqrt(3) / 2
    pts: list[tuple[float, float]] = []
    for row in range(10):
        for col in range(9):
            x = 1.05 + col * dx + (0.44 if row % 2 else 0.0)
            y = 5.8 + row * dy
            if 0.9 <= x <= 8.1 and 5.6 <= y <= 12.6:
                jitter_x = rng.uniform(-0.07, 0.07)
                jitter_y = rng.uniform(-0.07, 0.07)
                pts.append((x + jitter_x, y + jitter_y))

    segs = []
    seg_cols = []
    for i, (x1, y1) in enumerate(pts):
        for x2, y2 in pts[i + 1 :]:
            d = math.hypot(x2 - x1, y2 - y1)
            if 0.52 < d < 1.04:
                segs.append([(x1, y1), (x2, y2)])
                dist_center = math.hypot((x1 + x2) / 2 - 4.5, (y1 + y2) / 2 - 9.1)
                seg_cols.append(c3 if dist_center < 2.0 else c1 if dist_center < 3.4 else c2)

    ax.add_collection(LineCollection(segs, colors=seg_cols, linewidths=1.8, alpha=0.62))
    px = [p[0] for p in pts]
    py = [p[1] for p in pts]
    energy = [math.exp(-((x - 4.5) ** 2 + (y - 9.1) ** 2) / 7.5) for x, y in pts]
    ax.scatter(px, py, s=[60 + 260 * e for e in energy], c=energy, cmap="viridis", alpha=0.88, zorder=5)
    ax.scatter(px, py, s=16, color="#ffffff", alpha=0.9, zorder=6)

    sx = np.linspace(1.1, 7.9, 220)
    sy = 2.3 + 0.72 * np.exp(-((sx - 3.1) ** 2) / 0.25) + 0.58 * np.exp(-((sx - 5.2) ** 2) / 0.4) + 0.36 * np.exp(-((sx - 6.8) ** 2) / 0.18)
    ax.plot(sx, sy, color=c3, linewidth=2.0)
    ax.fill_between(sx, 2.1, sy, color=c1, alpha=0.22)
    return _fig_to_rgb_image(fig)


def _render_plasma_field(rng: np.random.Generator, palette: tuple) -> Image.Image:
    bg, c1, c2, c3 = palette
    fig, ax = _make_figure(bg)
    _draw_background_grid(ax, c1, alpha=0.07)

    cx, cy = 4.5, 9.0
    xg = np.linspace(0.6, 8.4, 240)
    yg = np.linspace(5.1, 12.9, 240)
    xx, yy = np.meshgrid(xg, yg)
    rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    theta = np.arctan2(yy - cy, xx - cx)
    ring = np.exp(-((rr - 2.15) ** 2) / 0.55) * (1.0 + 0.25 * np.sin(5 * theta + rng.uniform(0, 3)))
    cmap = _dark_cmap(bg, c2, "#fff7ed")
    ax.contourf(xx, yy, ring / (ring.max() + 1e-6), levels=np.linspace(0.08, 1.0, 28), cmap=cmap, alpha=0.88)

    t = np.linspace(0, 2 * math.pi, 500)
    for phase in np.linspace(0, 2 * math.pi, 10, endpoint=False):
        r_mod = 2.15 + 0.62 * np.cos(7 * t + phase)
        fx = cx + r_mod * np.cos(t)
        fy = cy + r_mod * np.sin(t)
        ax.plot(fx, fy, color=c1 if int(phase * 10) % 2 == 0 else c3, linewidth=1.15, alpha=0.58)

    bg_hex = f"#{bg[0]:02x}{bg[1]:02x}{bg[2]:02x}"
    ax.scatter([cx], [cy], s=900, color=bg_hex, edgecolor=c1, linewidth=2.0, zorder=5)
    return _fig_to_rgb_image(fig)


def _render_stress_mesh(rng: np.random.Generator, palette: tuple) -> Image.Image:
    bg, c1, c2, c3 = palette
    fig, ax = _make_figure(bg)
    _draw_background_grid(ax, c1, alpha=0.07)

    n_x, n_y = 9, 10
    xs = np.linspace(1.25, 7.75, n_x)
    ys = np.linspace(5.8, 12.4, n_y)
    xx, yy = np.meshgrid(xs, ys)
    dx = xx - 4.5
    dy = yy - 9.1
    rr = np.sqrt(dx**2 + dy**2 + 0.8)
    xw = xx + 0.30 * (dx / rr) * np.exp(-rr / 3.5)
    yw = yy + 0.30 * (dy / rr) * np.exp(-rr / 3.5)
    stress = np.exp(-((rr - 1.2) ** 2) / 2.8)
    cmap = _dark_cmap(bg, c2, c3)

    ax.contourf(xw, yw, stress / (stress.max() + 1e-6), levels=np.linspace(0.10, 1.0, 24), cmap=cmap, alpha=0.72)
    segs = []
    for r in range(n_y):
        for c in range(n_x):
            p = (float(xw[r, c]), float(yw[r, c]))
            if c + 1 < n_x:
                segs.append([p, (float(xw[r, c + 1]), float(yw[r, c + 1]))])
            if r + 1 < n_y:
                segs.append([p, (float(xw[r + 1, c]), float(yw[r + 1, c]))])
            if c + 1 < n_x and r + 1 < n_y:
                segs.append([p, (float(xw[r + 1, c + 1]), float(yw[r + 1, c + 1]))])
    ax.add_collection(LineCollection(segs, colors=c3, linewidths=0.95, alpha=0.58))
    ax.scatter(xw.ravel(), yw.ravel(), s=18, color=c1, alpha=0.75, zorder=5)
    return _fig_to_rgb_image(fig)


RENDERERS = {
    "quantum_wave": _render_quantum_wave,
    "airfoil_flow": _render_airfoil_flow,
    "neural_graph": _render_neural_graph,
    "orbital_sim": _render_orbital_sim,
    "molecular_lattice": _render_molecular_lattice,
    "plasma_field": _render_plasma_field,
    "stress_mesh": _render_stress_mesh,
}


def generate_procedural_scene(
    prompt: str,
    domain: str,
    hud_label: str,
    diagram_type: str | None,
    scene_idx: int,
    output_path: Path,
) -> Path:
    """Render a crisp dark sci-fi computational simulation frame as 1080x1920 PNG."""
    domain_key = domain if domain in PALETTES else "quantum"
    palette = PALETTES[domain_key]
    _, c1_hex, _, c3_hex = palette

    if not diagram_type or diagram_type not in RENDERERS:
        choices = DOMAIN_DEFAULT_DIAGRAMS.get(domain_key, list(DIAGRAM_TYPES))
        diagram_type = choices[(scene_idx - 1) % len(choices)]

    rng = np.random.default_rng(_seed_from_text(f"{prompt}-{scene_idx}-{diagram_type}"))
    base = RENDERERS[diagram_type](rng, palette)

    # Subtle glow pass + technical HUD framing
    glow = base.filter(ImageFilter.GaussianBlur(radius=14))
    blended = Image.blend(base, glow, alpha=0.22).convert("RGBA")

    overlay = Image.new("RGBA", (TARGET_W, TARGET_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Dark vignette top & bottom for crisp typography readability
    for y in range(0, 290):
        alpha = int(170 * (1 - y / 290) ** 1.4)
        draw.line([(0, y), (TARGET_W, y)], fill=(4, 7, 15, alpha))
    for y in range(int(TARGET_H * 0.60), TARGET_H):
        t = (y - TARGET_H * 0.60) / (TARGET_H * 0.40)
        alpha = int(215 * (t ** 1.25))
        draw.line([(0, y), (TARGET_W, y)], fill=(4, 7, 15, alpha))

    # Corner telemetry brackets (kept inside Ken Burns 11% zoom-safe margins)
    bracket_color = (0, 229, 255, 130)
    m, bl, bw = 104, 44, 3
    for (x0, y0, sx, sy) in [
        (m, 260, 1, 1),
        (TARGET_W - m, 260, -1, 1),
        (m, TARGET_H - 220, 1, -1),
        (TARGET_W - m, TARGET_H - 220, -1, -1),
    ]:
        draw.line([(x0, y0), (x0 + sx * bl, y0)], fill=bracket_color, width=bw)
        draw.line([(x0, y0), (x0, y0 + sy * bl)], fill=bracket_color, width=bw)

    # Center-top simulation label
    mono = _load_font(26, bold=True)
    small = _load_font(20, bold=False)
    label_text = (hud_label or diagram_type.replace("_", " ")).upper()[:28]
    draw.text((130, 286), f"SIM // {diagram_type.upper()}", font=small, fill=(148, 163, 184, 210))
    draw.text((130, 318), label_text, font=mono, fill=c3_hex)

    # Subtle scanlines
    for y in range(0, TARGET_H, 6):
        draw.line([(0, y), (TARGET_W, y)], fill=(255, 255, 255, 6))

    final = Image.alpha_composite(blended, overlay).convert("RGB")
    final.save(output_path, format="PNG", optimize=True)
    return output_path


def _is_billing_or_unavailable_error(err_msg: str) -> bool:
    lowered = err_msg.lower()
    keywords = [
        "billing",
        "free tier",
        "paid tier",
        "payment",
        "quota",
        "resource_exhausted",
        "permission_denied",
        "403",
        "402",
        "not found",
        "api_key_invalid",
    ]
    return any(k in lowered for k in keywords)


def generate_scene_visuals(
    scenes: list[dict[str, Any]],
    domain: str,
    api_key: str | None,
    work_dir: Path,
) -> tuple[list[Path], str]:
    """Generate 1080x1920 PNG visuals for every scene using hybrid Nano Banana + procedural fallback.

    Returns (list_of_image_paths, backend_summary).
    """
    print("--- STEP 4: Generating Multi-Scene Vertical Visuals (Hybrid Engine) ---")
    force_procedural = os.getenv("FORCE_PROCEDURAL_VISUALS", "").lower() == "true"
    image_models = [
        m.strip()
        for m in os.getenv("GEMINI_IMAGE_MODELS", ",".join(DEFAULT_IMAGE_MODELS)).split(",")
        if m.strip()
    ]
    image_size = os.getenv("IMAGE_SIZE", "1K").strip().upper()
    if image_size not in {"1K", "2K", "4K"}:
        image_size = "1K"

    client = None
    ai_enabled = bool(api_key) and not force_procedural
    if ai_enabled:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(
                    api_version="v1beta",
                    timeout=40000,
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )
        except Exception as exc:
            print(f"  [Visual Engine] Could not init Gemini client: {exc}")
            ai_enabled = False

    paths: list[Path] = []
    ai_count = 0
    proc_count = 0
    used_models: set[str] = set()

    for idx, scene in enumerate(scenes, 1):
        out_path = work_dir / f"scene_{idx}.png"
        visual_prompt = (scene.get("visual_prompt") or scene.get("narration") or domain).strip()
        enhanced_prompt = (
            f"{visual_prompt}. Ultra-detailed vertical 9:16 composition, photorealistic cinematic "
            "dark sci-fi engineering laboratory aesthetic, volumetric lighting, clean uncluttered lower "
            "third for captions, no text watermarks, no UI overlays, 8K render look."
        )

        generated = False
        if ai_enabled and client is not None:
            for model_name in image_models:
                try:
                    print(f"  [Visual Engine] Scene {idx}/{len(scenes)}: calling {model_name} ({image_size}, 9:16)...")
                    interaction = client.interactions.create(
                        model=model_name,
                        input=enhanced_prompt,
                        response_format={
                            "type": "image",
                            "mime_type": "image/png",
                            "aspect_ratio": "9:16",
                            "image_size": image_size,
                        },
                        timeout=40.0,
                    )
                    output_image = getattr(interaction, "output_image", None)
                    img_data = getattr(output_image, "data", None) if output_image else None
                    if img_data:
                        raw_bytes = base64.b64decode(img_data) if isinstance(img_data, str) else img_data
                        _normalize_to_portrait_png(raw_bytes, out_path)
                        ai_count += 1
                        used_models.add(model_name)
                        generated = True
                        print(f"  [Visual Engine] Scene {idx}: saved Nano Banana frame via {model_name}.")
                        break
                    else:
                        print(f"  [Visual Engine] {model_name} returned no image payload.")
                except Exception as exc:
                    err = str(exc)
                    low = err.lower()
                    print(f"  [Visual Engine Warning] {model_name} failed on scene {idx}: {err[:180]}")
                    if any(k in low for k in ("429", "quota", "exceeded", "billing", "free tier", "paid tier", "resource_exhausted", "403", "401", "402")):
                        print("  [Visual Engine] Paid/quota image limit detected; switching remaining scenes directly to procedural simulations.")
                        ai_enabled = False
                        break
                    if _is_billing_or_unavailable_error(err) and model_name == image_models[-1]:
                        print("  [Visual Engine] Image models unavailable on this key; switching remaining scenes to procedural simulations.")
                        ai_enabled = False
                    else:
                        time.sleep(1.5)

        if not generated:
            generate_procedural_scene(
                prompt=visual_prompt,
                domain=domain,
                hud_label=scene.get("hud_label", ""),
                diagram_type=scene.get("diagram_type"),
                scene_idx=idx,
                output_path=out_path,
            )
            proc_count += 1
            print(f"  [Visual Engine] Scene {idx}: rendered procedural simulation ({scene.get('diagram_type') or domain}).")

        paths.append(out_path)

    if ai_count and proc_count:
        summary = f"hybrid ({ai_count}x {','.join(sorted(used_models))} + {proc_count}x procedural)"
    elif ai_count:
        summary = f"ai ({ai_count}x {','.join(sorted(used_models))})"
    else:
        summary = f"procedural ({proc_count}x sci-fi simulations)"
    return paths, summary
