"""Trending topic discovery and history deduplication for Hypothesis Labs."""

from __future__ import annotations

import json
import os
import random
import re
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup

HISTORY_FILE = Path("topic_history.json")
USER_AGENT = "HypothesisLabsBot/1.0 (+https://github.com/HypothesisLabsAI/hypothesis-labs-automation)"
REQUEST_TIMEOUT = 15

# Domains aligned with the Hypothesis Labs channel description.
DOMAIN_KEYWORDS: dict[str, list[str]] = {
    "quantum": [
        "quantum", "qubit", "entanglement", "superconduct", "photon",
        "boson", "fermion", "casimir", "tunneling", "condensed matter",
        "topological", "metamaterial", "atomic clock", "fusion", "tokamak",
        "plasma", "antimatter", "dark matter", "neutrino", "gravitational",
    ],
    "aerodynamics": [
        "aerodynam", "hypersonic", "scramjet", "rocket", "propulsion",
        "thruster", "orbital", "spacecraft", "starship", "lift", "drag",
        "airflow", "wind tunnel", "drone", "evtol", "mach", "supersonic",
        "turbomachinery", "ramjet", "ion drive", "reentry",
    ],
    "mechanical": [
        "robot", "actuator", "exoskeleton", "bionic", "3d print", "lattice",
        "mechanical", "engine", "turbine", "gear", "compliant mechanism",
        "micro-machine", "hydraulic", "drone", "prosthetic", "autonomous",
        "drone swarm", "soft robotics", "origami", "kinematic",
    ],
    "chemistry": [
        "battery", "solid-state", "catalyst", "graphene", "alloy", "polymer",
        "molecule", "protein", "synthesis", "nanomaterial", "perovskite",
        "electrolyte", "electrochem", "carbon capture", "aerogel", "semiconductor",
        "supercapacitor", "hydrogen", "ceramic", "material",
    ],
    "ai": [
        "ai", "llm", "neural", "transformer", "diffusion", "model", "open-source",
        "open source", "agent", "chip", "gpu", "npu", "inference", "neuromorphic",
        "compute", "algorithm", "reinforcement learning", "synthetic", "robotics",
        "world model", "reasoning", "simulation", "weights", "benchmark",
    ],
}

OFFLINE_FALLBACK_TOPICS: list[dict[str, str]] = [
    {
        "title": "Magnetohydrodynamic Silent Airframes Without Moving Control Surfaces",
        "summary": "Speculative aircraft wing concepts using ionized airflow and magnetic fields to steer at supersonic speeds without flaps or rudders.",
        "source": "fallback",
        "source_name": "Hypothesis Labs Archive",
        "url": "",
        "domain": "aerodynamics",
    },
    {
        "title": "Photonic Neuromorphic Chips That Compute Matrix Multiplies at Light Speed",
        "summary": "Silicon waveguides and optical interferometers performing ultra-low-power neural inference using photons instead of electrons.",
        "source": "fallback",
        "source_name": "Hypothesis Labs Archive",
        "url": "",
        "domain": "ai",
    },
    {
        "title": "Room-Temperature Acoustic Levitation Lattices for Containerless Chemistry",
        "summary": "Using phased ultrasonic emitter arrays to suspend and fuse reactive molten droplets mid-air without touching crucible walls.",
        "source": "fallback",
        "source_name": "Hypothesis Labs Archive",
        "url": "",
        "domain": "chemistry",
    },
    {
        "title": "Programmable Mechanical Metamaterials That Morph Stiffness on Demand",
        "summary": "Architected 3D-printed cellular lattices using bistable hinges to switch between rigid armor and shock-absorbing cushions.",
        "source": "fallback",
        "source_name": "Hypothesis Labs Archive",
        "url": "",
        "domain": "mechanical",
    },
    {
        "title": "Quantum Error-Corrected Topological Qubits Built From Majorana Modes",
        "summary": "How braiding exotic quasiparticles could geometrically shield quantum information from decoherence without massive overhead.",
        "source": "fallback",
        "source_name": "Hypothesis Labs Archive",
        "url": "",
        "domain": "quantum",
    },
    {
        "title": "Rotating Detonation Rocket Engines With Continuous Pressure-Gain Combustion",
        "summary": "Replacing constant-pressure combustion with a supersonic spinning detonation wave to push rocket specific impulse higher.",
        "source": "fallback",
        "source_name": "Hypothesis Labs Archive",
        "url": "",
        "domain": "aerodynamics",
    },
    {
        "title": "Self-Healing Ionic Skin Batteries for Structural Robotics",
        "summary": "Turning a robot's outer shell into a solid-state energy store that reroutes ions and seals punctures automatically.",
        "source": "fallback",
        "source_name": "Hypothesis Labs Archive",
        "url": "",
        "domain": "chemistry",
    },
    {
        "title": "Sparse Mixture-of-Depths Transformers Running on Consumer Edge GPUs",
        "summary": "Dynamic token routing architectures where neural networks skip unnecessary layers for easy tokens to slash compute.",
        "source": "fallback",
        "source_name": "Hypothesis Labs Archive",
        "url": "",
        "domain": "ai",
    },
    {
        "title": "Origami Deployable Solar Arrays Driven by Shape-Memory Alloys",
        "summary": "Zero-motor orbital megastructures that fold into tiny rocket fairings and expand smoothly from solar thermal heating.",
        "source": "fallback",
        "source_name": "Hypothesis Labs Archive",
        "url": "",
        "domain": "mechanical",
    },
    {
        "title": "Time-Crystal Sensors for Ultra-Precise Quantum Navigation Without GPS",
        "summary": "Driving many-body quantum systems into discrete time-translation symmetry breaking to create hyper-stable inertial clocks.",
        "source": "fallback",
        "source_name": "Hypothesis Labs Archive",
        "url": "",
        "domain": "quantum",
    },
    {
        "title": "Air-Breathing Electric Ion Thrusters Harvesting Upper-Atmosphere Drag",
        "summary": "Ultra-low-orbit satellites scooping residual nitrogen and oxygen atoms to ionize and fire back as propellant indefinitely.",
        "source": "fallback",
        "source_name": "Hypothesis Labs Archive",
        "url": "",
        "domain": "aerodynamics",
    },
    {
        "title": "Bio-Inspired Liquid Metal Actuators Powered by Micro-Electrochemical Waves",
        "summary": "Replacing rigid motors and gears with surface-tension-driven gallium alloy muscles for silent micro-robotics.",
        "source": "fallback",
        "source_name": "Hypothesis Labs Archive",
        "url": "",
        "domain": "mechanical",
    },
]

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "over",
    "using", "via", "new", "how", "why", "what", "could", "can", "are",
    "was", "were", "has", "have", "been", "about", "more", "than", "based",
    "towards", "toward", "study", "paper", "show", "shows", "first", "high",
    "large", "model", "models", "system", "systems", "speculative", "theory",
    "theoretical", "hypothesis", "engineering", "science", "tech", "news",
}


@dataclass
class TopicCandidate:
    title: str
    summary: str
    source: str
    source_name: str
    url: str = ""
    domain: str = "ai"
    score: float = 1.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _normalize_tokens(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]{3,}", text.lower())
    return {w for w in words if w not in STOPWORDS}


def infer_domain(text: str) -> str:
    lowered = text.lower()
    scores: dict[str, int] = {}
    for domain, keywords in DOMAIN_KEYWORDS.items():
        scores[domain] = sum(1 for kw in keywords if kw in lowered)
    best_domain = max(scores, key=lambda d: scores[d])
    if scores[best_domain] == 0:
        return random.choice(list(DOMAIN_KEYWORDS.keys()))
    return best_domain


def _is_relevant_tech_science(text: str) -> bool:
    lowered = text.lower()
    hits = sum(
        1
        for kws in DOMAIN_KEYWORDS.values()
        for kw in kws
        if len(kw) >= 4 and kw in lowered
    )
    return hits >= 1


def _http_get(url: str, params: dict[str, Any] | None = None) -> requests.Response:
    return requests.get(
        url,
        params=params,
        headers={"User-Agent": USER_AGENT},
        timeout=REQUEST_TIMEOUT,
    )


def fetch_arxiv_topics(max_results: int = 24) -> list[TopicCandidate]:
    """Fetch recent arXiv papers across physics, quantum, AI, aerospace, and materials."""
    categories = [
        "quant-ph",
        "physics.flu-dyn",
        "physics.app-ph",
        "cond-mat.mtrl-sci",
        "cs.AI",
        "cs.RO",
        "astro-ph.IM",
    ]
    query = " OR ".join(f"cat:{c}" for c in categories)
    resp = _http_get(
        "https://export.arxiv.org/api/query",
        params={
            "search_query": query,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
            "max_results": str(max_results),
        },
    )
    resp.raise_for_status()
    root = ET.fromstring(resp.text)
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    candidates: list[TopicCandidate] = []
    for entry in root.findall("atom:entry", ns):
        title = " ".join((entry.findtext("atom:title", "", ns) or "").split())
        summary = " ".join((entry.findtext("atom:summary", "", ns) or "").split())[:500]
        url = (entry.findtext("atom:id", "", ns) or "").strip()
        if not title:
            continue
        candidates.append(
            TopicCandidate(
                title=title,
                summary=summary,
                source="arxiv",
                source_name="arXiv Preprint",
                url=url,
                domain=infer_domain(f"{title} {summary}"),
                score=1.2,
            )
        )
    return candidates


def fetch_hacker_news_topics(limit: int = 12) -> list[TopicCandidate]:
    """Fetch trending Hacker News stories relevant to science, AI, and engineering."""
    from concurrent.futures import ThreadPoolExecutor

    ids_resp = _http_get("https://hacker-news.firebaseio.com/v0/topstories.json")
    ids_resp.raise_for_status()
    story_ids = ids_resp.json()[:50]

    def _fetch_item(story_id: int) -> dict[str, Any]:
        try:
            item_resp = _http_get(f"https://hacker-news.firebaseio.com/v0/item/{story_id}.json")
            return item_resp.json() or {}
        except Exception:
            return {}

    candidates: list[TopicCandidate] = []
    with ThreadPoolExecutor(max_workers=10) as pool:
        for story_id, item in zip(story_ids, pool.map(_fetch_item, story_ids)):
            title = (item.get("title") or "").strip()
            url = (item.get("url") or f"https://news.ycombinator.com/item?id={story_id}").strip()
            score = int(item.get("score") or 0)
            if not title or score < 40:
                continue
            if not _is_relevant_tech_science(title):
                continue
            candidates.append(
                TopicCandidate(
                    title=title,
                    summary=f"Trending on Hacker News ({score} points): {title}",
                    source="hacker_news",
                    source_name="Hacker News",
                    url=url,
                    domain=infer_domain(title),
                    score=min(2.0, 0.8 + score / 400.0),
                )
            )
            if len(candidates) >= limit:
                break
    return candidates


def fetch_github_trending_topics(limit: int = 12) -> list[TopicCandidate]:
    """Fetch trending open-source repositories from GitHub Trending with Search API fallback."""
    candidates: list[TopicCandidate] = []
    try:
        resp = _http_get("https://github.com/trending?since=daily")
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        for article in soup.select("article.Box-row")[:25]:
            link = article.select_one("h2 a")
            if not link:
                continue
            repo_path = " ".join(link.get_text(" ", strip=True).split()).replace(" / ", "/")
            href = (link.get("href") or "").strip()
            url = f"https://github.com{href}" if href.startswith("/") else href
            desc_el = article.select_one("p")
            desc = " ".join(desc_el.get_text(" ", strip=True).split()) if desc_el else ""
            if not repo_path:
                continue
            if desc and not _is_relevant_tech_science(f"{repo_path} {desc}"):
                continue
            candidates.append(
                TopicCandidate(
                    title=f"Open-Source Repo: {repo_path} — {desc[:120]}".strip(" —"),
                    summary=desc or f"Trending GitHub repository: {repo_path}",
                    source="github_trending",
                    source_name="GitHub Trending",
                    url=url,
                    domain=infer_domain(f"{repo_path} {desc}"),
                    score=1.1,
                )
            )
            if len(candidates) >= limit:
                break
    except Exception as exc:
        print(f"  [Topics] GitHub Trending HTML fetch skipped: {exc}")

    if not candidates:
        since = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")
        resp = _http_get(
            "https://api.github.com/search/repositories",
            params={
                "q": f"created:>{since} stars:>50",
                "sort": "stars",
                "order": "desc",
                "per_page": str(limit),
            },
        )
        resp.raise_for_status()
        for repo in resp.json().get("items", []):
            name = repo.get("full_name", "")
            desc = repo.get("description") or ""
            url = repo.get("html_url", "")
            stars = repo.get("stargazers_count", 0)
            if not name:
                continue
            candidates.append(
                TopicCandidate(
                    title=f"Open-Source Repo: {name} — {desc[:120]}".strip(" —"),
                    summary=f"{desc} ({stars} GitHub stars this week)".strip(),
                    source="github_trending",
                    source_name="GitHub Trending (Search)",
                    url=url,
                    domain=infer_domain(f"{name} {desc}"),
                    score=1.0,
                )
            )
    return candidates


def fetch_rss_news_topics(limit: int = 16) -> list[TopicCandidate]:
    """Fetch trending science & engineering news from public RSS feeds."""
    feeds = [
        ("ScienceDaily Tech", "https://www.sciencedaily.com/rss/matter_energy/engineering.xml"),
        ("ScienceDaily Quantum", "https://www.sciencedaily.com/rss/matter_energy/quantum_physics.xml"),
        ("Phys.org Tech", "https://phys.org/rss-feed/technology-news/"),
        ("Quanta Magazine", "https://www.quantamagazine.org/feed/"),
        (
            "Google News SciTech",
            "https://news.google.com/rss/search?q="
            + quote_plus("quantum OR hypersonic OR fusion OR \"new material\" OR robotics breakthrough when:3d")
            + "&hl=en-US&gl=US&ceid=US:en",
        ),
    ]
    random.shuffle(feeds)
    candidates: list[TopicCandidate] = []
    for name, url in feeds:
        if len(candidates) >= limit:
            break
        try:
            resp = _http_get(url)
            resp.raise_for_status()
            root = ET.fromstring(resp.content)
            for item in root.findall(".//item")[:5]:
                title = " ".join((item.findtext("title") or "").split())
                desc_raw = item.findtext("description") or ""
                desc = BeautifulSoup(desc_raw, "html.parser").get_text(" ", strip=True)[:350]
                link = (item.findtext("link") or "").strip()
                if not title:
                    continue
                candidates.append(
                    TopicCandidate(
                        title=title,
                        summary=desc or title,
                        source="rss_news",
                        source_name=name,
                        url=link,
                        domain=infer_domain(f"{title} {desc}"),
                        score=1.15,
                    )
                )
        except Exception as exc:
            print(f"  [Topics] RSS feed '{name}' skipped: {exc}")
    return candidates


def fetch_gemini_grounded_topics(
    api_key: str | None,
    text_models: list[str],
    limit: int = 5,
) -> list[TopicCandidate]:
    """Use Gemini with live Google Search grounding to discover breaking topics."""
    if not api_key:
        return []
    try:
        from google import genai
    except ImportError:
        return []

    prompt = (
        f"Search the live web for {limit} fascinating, recent (past 7 days) breakthroughs, "
        "open-source releases, emerging scientific papers, or trending engineering concepts across "
        "artificial intelligence, aerodynamics, mechanical design, chemistry, materials science, "
        "and quantum mechanics that make great 'what if' speculative engineering Shorts.\n\n"
        "Return ONLY a JSON array (no markdown commentary) where each object has keys:\n"
        '{"title": "...", "summary": "1-2 concise sentences", "domain": "quantum|aerodynamics|mechanical|chemistry|ai", "url": "source URL or empty string", "source_name": "publication or site"}'
    )

    from google.genai import types

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            api_version="v1beta",
            timeout=30000,
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )
    for model_name in text_models:
        try:
            print(f"  [Topics] Querying Gemini Search grounding ({model_name})...")
            interaction = client.interactions.create(
                model=model_name,
                input=prompt,
                tools=[{"type": "google_search"}],
                timeout=30.0,
            )
            raw_text = (interaction.output_text or "").strip()
            parsed = _extract_json_array(raw_text)
            candidates: list[TopicCandidate] = []
            for item in parsed:
                if not isinstance(item, dict) or not item.get("title"):
                    continue
                domain = str(item.get("domain") or "").lower().strip()
                if domain not in DOMAIN_KEYWORDS:
                    domain = infer_domain(f"{item['title']} {item.get('summary', '')}")
                candidates.append(
                    TopicCandidate(
                        title=str(item["title"]).strip(),
                        summary=str(item.get("summary") or item["title"]).strip()[:450],
                        source="gemini_search",
                        source_name=str(item.get("source_name") or "Google Search Grounding").strip(),
                        url=str(item.get("url") or "").strip(),
                        domain=domain,
                        score=1.35,
                    )
                )
            if candidates:
                print(f"  [Topics] Gemini Search returned {len(candidates)} grounded topic(s).")
                return candidates
        except Exception as exc:
            err = str(exc)
            print(f"  [Topics] Gemini Search ({model_name}) failed: {err[:160]}")
            low = err.lower()
            if any(k in low for k in ("401", "403", "429", "quota", "exceeded", "billing", "resource_exhausted")):
                print("  [Topics] Skipping remaining Gemini Search grounding models (quota/billing/auth limit).")
                break
    return []


def _extract_json_array(raw_text: str) -> list[Any]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text.strip(), flags=re.IGNORECASE)
    try:
        data = json.loads(cleaned)
        return data if isinstance(data, list) else []
    except json.JSONDecodeError:
        match = re.search(r"\[.*\]", cleaned, re.DOTALL)
        if not match:
            return []
        try:
            data = json.loads(match.group(0))
            return data if isinstance(data, list) else []
        except json.JSONDecodeError:
            return []


def load_history(path: Path = HISTORY_FILE) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_history(entries: list[dict[str, Any]], path: Path = HISTORY_FILE) -> None:
    path.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def is_duplicate(candidate: TopicCandidate, history: list[dict[str, Any]], threshold: float = 0.55) -> bool:
    cand_tokens = _normalize_tokens(candidate.title)
    cand_url = candidate.url.strip().lower().rstrip("/")
    for entry in history:
        prev_url = str(entry.get("url") or "").strip().lower().rstrip("/")
        if cand_url and prev_url and cand_url == prev_url:
            return True
        prev_title = str(entry.get("topic_title") or entry.get("title") or "")
        prev_tokens = _normalize_tokens(prev_title)
        if cand_tokens and prev_tokens:
            overlap = len(cand_tokens & prev_tokens)
            union = len(cand_tokens | prev_tokens)
            if union > 0 and (overlap / union) >= threshold:
                return True
    return False


def record_topic(
    topic: TopicCandidate,
    video_title: str,
    video_id: str | None,
    privacy_status: str,
    path: Path = HISTORY_FILE,
) -> None:
    history = load_history(path)
    history.append(
        {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "video_id": video_id or "",
            "video_title": video_title,
            "topic_title": topic.title,
            "domain": topic.domain,
            "source": topic.source,
            "source_name": topic.source_name,
            "url": topic.url,
            "privacy_status": privacy_status,
        }
    )
    # Keep last 500 records so the repo JSON stays compact.
    save_history(history[-500:], path)


def pick_trending_topic(
    api_key: str | None = None,
    text_models: list[str] | None = None,
    history_path: Path = HISTORY_FILE,
) -> TopicCandidate:
    """Gather candidates from all 4 trending sources and pick a random fresh one."""
    print("--- STEP 1: Discovering Trending Science & Engineering Topics ---")
    history = load_history(history_path)
    models = text_models or [
        "gemini-helium",
        "gemini-4-hydrogen",
        "gemini-3.8-flash",
        "gemini-3.5-flash-lite",
    ]

    by_source: dict[str, list[TopicCandidate]] = {}

    # 1. arXiv recent papers
    try:
        items = fetch_arxiv_topics()
        fresh = [c for c in items if not is_duplicate(c, history)]
        if fresh:
            by_source["arxiv"] = fresh
            print(f"  [Topics] arXiv: {len(fresh)} fresh candidate(s)")
    except Exception as exc:
        print(f"  [Topics] arXiv failed: {exc}")

    # 2. Hacker News
    try:
        items = fetch_hacker_news_topics()
        fresh = [c for c in items if not is_duplicate(c, history)]
        if fresh:
            by_source["hacker_news"] = fresh
            print(f"  [Topics] Hacker News: {len(fresh)} fresh candidate(s)")
    except Exception as exc:
        print(f"  [Topics] Hacker News failed: {exc}")

    # 3. GitHub Trending
    try:
        items = fetch_github_trending_topics()
        fresh = [c for c in items if not is_duplicate(c, history)]
        if fresh:
            by_source["github_trending"] = fresh
            print(f"  [Topics] GitHub Trending: {len(fresh)} fresh candidate(s)")
    except Exception as exc:
        print(f"  [Topics] GitHub Trending failed: {exc}")

    # 4. Science & Tech RSS News
    try:
        items = fetch_rss_news_topics()
        fresh = [c for c in items if not is_duplicate(c, history)]
        if fresh:
            by_source["rss_news"] = fresh
            print(f"  [Topics] RSS News: {len(fresh)} fresh candidate(s)")
    except Exception as exc:
        print(f"  [Topics] RSS News failed: {exc}")

    # 5. Gemini live Google Search grounding (always consulted if key exists)
    if os.getenv("DISABLE_GEMINI_SEARCH", "").lower() != "true":
        try:
            items = fetch_gemini_grounded_topics(api_key, models)
            fresh = [c for c in items if not is_duplicate(c, history)]
            if fresh:
                by_source["gemini_search"] = fresh
                print(f"  [Topics] Gemini Search: {len(fresh)} fresh candidate(s)")
        except Exception as exc:
            print(f"  [Topics] Gemini Search failed: {exc}")

    if by_source:
        # Pick a random source first so every source gets fair rotation over time.
        chosen_source = random.choice(list(by_source.keys()))
        pool = by_source[chosen_source]
        # Prefer topics from less-recently-used domains to maximize channel variety.
        recent_domains = [e.get("domain") for e in history[-4:]]
        weights = [
            c.score * (0.45 if c.domain in recent_domains else 1.35)
            for c in pool
        ]
        chosen = random.choices(pool, weights=weights, k=1)[0]
        print(f"  [Topics] Selected [{chosen.source_name} | {chosen.domain}]: {chosen.title}")
        return chosen

    # Offline fallback bank filtered against history.
    fallbacks = [TopicCandidate(**item) for item in OFFLINE_FALLBACK_TOPICS]
    fresh_fallbacks = [c for c in fallbacks if not is_duplicate(c, history)]
    chosen = random.choice(fresh_fallbacks or fallbacks)
    print(f"  [Topics] All live sources unavailable; using archive topic [{chosen.domain}]: {chosen.title}")
    return chosen
