"""Speculative engineering Shorts script generator for Hypothesis Labs."""

from __future__ import annotations

import json
import os
import random
import re
import time
from typing import Any

from topics import TopicCandidate

DEFAULT_TEXT_MODELS = [
    "gemini-helium",
    "gemini-4-hydrogen",
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
]

SYSTEM_INSTRUCTION = """You are the lead writer and scientific storyteller for 'Hypothesis Labs' — the ultimate digital proving ground for speculative engineering, theoretical physics, and future technology.

Channel ethos:
- We take cutting-edge open-source code, emerging scientific papers, and raw engineering concepts and push them to their absolute limits.
- Domains: artificial intelligence, aerodynamics, mechanical design, chemistry, materials science, and quantum mechanics.
- Through computational simulations and AI-assisted design modeling, we explore bold "what if" scenarios.
- Epistemic honesty: ALWAYS clearly frame speculative leaps as theoretical, hypothetical, or speculative design studies — NEVER claim a concept is a commercial product, official announcement, or validated physical proof.

Output rules:
- Return ONLY a valid JSON object (no markdown fences, no commentary outside JSON).
- Target a punchy 45-56 second YouTube Short (~95 to 118 spoken words total across EXACTLY 5 scenes).
- Use this exact JSON schema:
{
  "title": "Engaging click-worthy title under 65 chars containing a speculative qualifier like Could, Speculative, Theoretical, What If, or Hypothesis",
  "domain": "quantum|aerodynamics|mechanical|chemistry|ai",
  "hook_label": "2-3 WORD UPPERCASE BADGE",
  "description_summary": "2 concise sentences explaining the real inspiration and the speculative leap.",
  "tags": ["8-12", "short", "topic", "tags"],
  "scenes": [
    {
      "narration": "Clean spoken text (~18-23 words). NO hashtags, NO emojis, NO bracketed cues, NO markdown. Gripping pacing.",
      "visual_prompt": "Detailed photorealistic vertical 9:16 dark sci-fi 3D render prompt matching this scene. No text in image.",
      "diagram_type": "quantum_wave|airfoil_flow|neural_graph|orbital_sim|molecular_lattice|plasma_field|stress_mesh",
      "hud_label": "SHORT 2-3 WORD TELEMETRY LABEL"
    }
  ]
}

Scene arc (5 scenes):
1. Hook: Provocative "what if" opening tied to the trending source concept.
2. Core Science/Code: Briefly ground the real emerging paper, repo, or engineering principle.
3. Speculative Push: Push the architecture/design to its extreme theoretical limit.
4. Physics Bottleneck: Real constraint (thermodynamics, decoherence, drag, compute, materials) that stands in the way.
5. Closing Thought: Crisp reflective takeaway + short question inviting viewers to debate in comments.
"""

FALLBACK_SCRIPTS: list[dict[str, Any]] = [
    {
        "title": "Could Ionized Air Replace Every Jet Wing Flap?",
        "domain": "aerodynamics",
        "hook_label": "FLUID CONTROL",
        "description_summary": "Inspired by plasma actuator research, this speculative study imagines aircraft wings steered purely by electromagnetic airflow rather than mechanical hinges.",
        "tags": ["aerodynamics", "hypersonic", "plasma", "aviation", "CFD", "physics", "engineering", "futuretech"],
        "scenes": [
            {
                "narration": "What if supersonic aircraft abandoned every mechanical flap, rudder, and hinge, steering silently through the sky using nothing but sculpted sheets of ionized air?",
                "visual_prompt": "Sleek matte black futuristic delta-wing aircraft flying through dark twilight clouds with subtle glowing cyan ionized airflow ribbons hugging the wing edges",
                "diagram_type": "airfoil_flow",
                "hud_label": "MACH 4.2 BOUNDARY",
            },
            {
                "narration": "Experimental dielectric-barrier plasma actuators already nudge boundary-layer airflow with electric fields, delaying turbulence across wind-tunnel airfoils without a single moving screw.",
                "visual_prompt": "Close-up of a dark carbon-fiber wind tunnel wing model with electric blue plasma filaments curving laminar smoke streams around the leading edge",
                "diagram_type": "airfoil_flow",
                "hud_label": "PLASMA ACTUATOR",
            },
            {
                "narration": "Push that concept to its speculative limit: a seamless metamaterial fuselage wrapping thousands of addressable electrodes that reshape lift vectors in microseconds.",
                "visual_prompt": "Exploded architectural cutaway of a speculative aerospace wing showing glowing hexagonal electrode grids embedded beneath dark ceramic thermal tiles",
                "diagram_type": "stress_mesh",
                "hud_label": "ACTIVE SKIN GRID",
            },
            {
                "narration": "In real physics, the bottleneck hits hard: ionizing dense Mach-scale airflow demands megawatts of electrical power and sheds brutal waste heat across leading edges.",
                "visual_prompt": "Thermal simulation look of an aerospace leading edge glowing intense amber and violet under hypersonic shockwave compression inside a dark lab",
                "diagram_type": "plasma_field",
                "hud_label": "THERMAL LOAD 1.8MW",
            },
            {
                "narration": "Even if pure plasma steering remains speculative fiction today, hybrid micro-control surfaces may arrive first. Which bottleneck breaks this design first—power density or heat?",
                "visual_prompt": "High-altitude silhouette of an experimental blended-wing craft gliding beneath deep orbital twilight stars with faint cyan ionization trails",
                "diagram_type": "orbital_sim",
                "hud_label": "HYPOTHESIS CHECK",
            },
        ],
    },
    {
        "title": "Speculative Photonic Chips Computing at Light Speed",
        "domain": "ai",
        "hook_label": "OPTICAL COMPUTE",
        "description_summary": "Exploring optical neural accelerators where laser interference performs matrix multiplication with a fraction of electronic heat dissipation.",
        "tags": ["artificialintelligence", "photonics", "hardware", "computing", "chips", "optics", "llm", "futuretech"],
        "scenes": [
            {
                "narration": "What if future AI clusters dropped copper transistors entirely, multiplying billion-parameter neural weights by bouncing synchronized laser beams through microscopic glass mazes?",
                "visual_prompt": "Macro cinematic shot of a dark obsidian silicon-photonic processor wafer glowing with intricate cyan and violet optical laser waveguides",
                "diagram_type": "neural_graph",
                "hud_label": "OPTICAL TENSOR",
            },
            {
                "narration": "Silicon photonics already moves data between racks with photons. Using Mach-Zehnder interferometers, light waves literally add and multiply matrices passively as they interfere.",
                "visual_prompt": "Ultra-detailed 3D visualization of converging laser interference beams splitting through crystalline nanoscale optical couplers inside a dark chamber",
                "diagram_type": "quantum_wave",
                "hud_label": "INTERFERENCE MAC",
            },
            {
                "narration": "Taken to a theoretical extreme, a stacked three-dimensional optical core could run continuous inference near light latency while cutting resistive thermal loss dramatically.",
                "visual_prompt": "Futuristic vertically stacked transparent photonic cube suspended in a precision optical laboratory with soft glowing light pathways connecting every layer",
                "diagram_type": "neural_graph",
                "hud_label": "3D WAVEGUIDE CORE",
            },
            {
                "narration": "The brutal engineering catch is precision: microscopic thermal drift shifts phase alignment, and converting signals back and forth to electronic memory still burns major energy.",
                "visual_prompt": "Precision optical metrology bench with glowing amber thermal distortion ripples distorting laser beam alignment across dark anodized metal mounts",
                "diagram_type": "molecular_lattice",
                "hud_label": "PHASE DRIFT LIMIT",
            },
            {
                "narration": "This remains an active theoretical frontier, not a drop-in GPU replacement yet. Could hybrid optical-electronic chips actually break the AI energy wall?",
                "visual_prompt": "Wide cinematic view of a sleek next-generation dark research server vault illuminated by subtle fiber-optic cyan ribbons reflecting off polished glass",
                "diagram_type": "neural_graph",
                "hud_label": "ENERGY HORIZON",
            },
        ],
    },
    {
        "title": "Theoretical Self-Healing Batteries as Robot Armor",
        "domain": "chemistry",
        "hook_label": "STRUCTURAL POWER",
        "description_summary": "A speculative materials study blending solid-state electrolytes with damage-tolerant composite shells for autonomous robotics.",
        "tags": ["chemistry", "batteries", "materials", "robotics", "solidstate", "nanotech", "engineering", "futuretech"],
        "scenes": [
            {
                "narration": "What if a robot carried no battery pack at all—because its entire armored carbon shell stored energy and sealed cracks automatically after impact?",
                "visual_prompt": "Futuristic dark matte robotic torso plate revealing subtle glowing emerald solid-state energy veins beneath translucent layered carbon weave",
                "diagram_type": "molecular_lattice",
                "hud_label": "IONIC COMPOSITE",
            },
            {
                "narration": "Materials researchers already build structural batteries by pairing carbon fibers as electrodes with solid polymer electrolytes that hold mechanical load while shuttling ions.",
                "visual_prompt": "Macro scientific render of woven carbon fiber layers sandwiched around glowing turquoise solid-state electrolyte crystal membranes",
                "diagram_type": "molecular_lattice",
                "hud_label": "SOLID ELECTROLYTE",
            },
            {
                "narration": "Pushed into speculative design, adding reversible supramolecular bonds lets micro-fractures zip back together, rerouting current around damaged cells without catastrophic short circuits.",
                "visual_prompt": "Close-up of a micro-crack in a dark metallic composite shell fusing shut with luminous green molecular cross-links inside a dark lab",
                "diagram_type": "stress_mesh",
                "hud_label": "SELF-HEAL LATTICE",
            },
            {
                "narration": "Still, chemistry refuses easy wins: structural strength trades directly against energy density, and repeated thermal flexing slowly degrades ion conductivity over hundreds of cycles.",
                "visual_prompt": "Laboratory stress-testing rig applying compression loads to a glowing dark composite panel with subtle heatmap strain contours",
                "diagram_type": "stress_mesh",
                "hud_label": "CYCLE FATIGUE",
            },
            {
                "narration": "Fully self-healing armor batteries are strictly theoretical right now, yet drones and spacecraft crave every saved gram. Would you trust energy stored inside your hull?",
                "visual_prompt": "Autonomous dark futuristic exploration drone hovering in low ambient studio light with subtle emerald status seams along its structural frame",
                "diagram_type": "orbital_sim",
                "hud_label": "MASS EFFICIENCY",
            },
        ],
    },
]

VALID_DOMAINS = {"quantum", "aerodynamics", "mechanical", "chemistry", "ai"}
VALID_DIAGRAMS = {
    "quantum_wave",
    "airfoil_flow",
    "neural_graph",
    "orbital_sim",
    "molecular_lattice",
    "plasma_field",
    "stress_mesh",
}


def _extract_json_object(raw_text: str) -> dict[str, Any] | None:
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE).strip()
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if not match:
            return None
        try:
            parsed = json.loads(match.group(0))
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None


def _sanitize_script(data: dict[str, Any], topic: TopicCandidate) -> dict[str, Any] | None:
    scenes_raw = data.get("scenes")
    if not isinstance(scenes_raw, list) or len(scenes_raw) < 3:
        return None

    clean_scenes: list[dict[str, str]] = []
    for item in scenes_raw[:6]:
        if not isinstance(item, dict):
            continue
        narration = re.sub(r"[*_`#\[\]]", "", str(item.get("narration") or "")).strip()
        narration = " ".join(narration.split())
        visual_prompt = re.sub(r"[*_`#\[\]]", "", str(item.get("visual_prompt") or "")).strip()
        diagram_type = str(item.get("diagram_type") or "").strip().lower()
        if diagram_type not in VALID_DIAGRAMS:
            diagram_type = ""
        hud_label = " ".join(str(item.get("hud_label") or "").upper().split())[:26]
        if narration:
            clean_scenes.append(
                {
                    "narration": narration,
                    "visual_prompt": visual_prompt or f"Cinematic dark sci-fi visualization of {topic.title}",
                    "diagram_type": diagram_type,
                    "hud_label": hud_label or "SPECULATIVE MODEL",
                }
            )

    if len(clean_scenes) < 3:
        return None

    title = " ".join(re.sub(r"[*_`#]", "", str(data.get("title") or topic.title)).split())[:68]
    domain = str(data.get("domain") or topic.domain).lower().strip()
    if domain not in VALID_DOMAINS:
        domain = topic.domain if topic.domain in VALID_DOMAINS else "quantum"

    hook_label = " ".join(str(data.get("hook_label") or "SPECULATIVE STUDY").upper().split())[:24]
    description_summary = " ".join(str(data.get("description_summary") or topic.summary).split())[:350]
    tags_raw = data.get("tags") if isinstance(data.get("tags"), list) else []
    tags = [str(t).strip().lstrip("#") for t in tags_raw if str(t).strip()][:12]

    return {
        "title": title,
        "domain": domain,
        "hook_label": hook_label,
        "description_summary": description_summary,
        "tags": tags,
        "scenes": clean_scenes,
    }


def generate_script(
    topic: TopicCandidate,
    api_key: str | None = None,
    text_models: list[str] | None = None,
) -> tuple[dict[str, Any], str]:
    """Generate a structured 5-scene Shorts script grounded in `topic`.

    Returns (script_dict, model_used).
    """
    print("--- STEP 2: Writing Hypothesis Labs Speculative Script ---")
    models = text_models or [
        m.strip()
        for m in os.getenv("GEMINI_TEXT_MODELS", ",".join(DEFAULT_TEXT_MODELS)).split(",")
        if m.strip()
    ]

    user_prompt = (
        f"Trending inspiration ({topic.source_name}, domain: {topic.domain}):\n"
        f"Title: {topic.title}\n"
        f"Summary: {topic.summary}\n"
        f"URL: {topic.url or 'N/A'}\n\n"
        "Transform this trending concept into a bold, scientifically grounded Hypothesis Labs "
        "5-scene vertical Short script strictly following the JSON schema."
    )

    if api_key:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(
                    api_version="v1beta",
                    timeout=45000,
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )
            for model_name in models:
                print(f"  [Script Engine] Trying {model_name}...")
                for attempt in range(1, 3):
                    try:
                        interaction = client.interactions.create(
                            model=model_name,
                            system_instruction=SYSTEM_INSTRUCTION,
                            input=user_prompt,
                            generation_config={"temperature": 0.75},
                            timeout=45.0,
                        )
                        raw_text = (interaction.output_text or "").strip()
                        parsed = _extract_json_object(raw_text)
                        if parsed:
                            sanitized = _sanitize_script(parsed, topic)
                            if sanitized:
                                total_words = sum(len(s["narration"].split()) for s in sanitized["scenes"])
                                print(
                                    f"  [Script Engine] Generated via {model_name}: "
                                    f"'{sanitized['title']}' ({len(sanitized['scenes'])} scenes, {total_words} words)"
                                )
                                return sanitized, model_name
                        print(f"  [Script Engine Warning] {model_name} returned unparseable JSON (attempt {attempt}).")
                    except Exception as exc:
                        err = str(exc)
                        print(f"  [Script Engine Warning] {model_name} attempt {attempt} failed: {err[:160]}")
                        low = err.lower()
                        if any(code in low for code in ("404", "401", "403", "429", "quota", "exceeded", "billing")):
                            break
                        time.sleep(2.0 * attempt)
        except Exception as exc:
            print(f"  [Script Engine Warning] Client init error: {exc}")

    print("  [Script Engine] Gemini text models unavailable; selecting domain-matched fallback storyboard.")
    domain_matches = [s for s in FALLBACK_SCRIPTS if s["domain"] == topic.domain]
    chosen = json.loads(json.dumps(random.choice(domain_matches or FALLBACK_SCRIPTS)))
    return chosen, "offline-fallback"
