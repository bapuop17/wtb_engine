"""V121 Dynamic Multi-Topic 3D Cinema & Geonews Map Engine for World Talk Brief.

Every sentence dynamically routes to the exact 3D visual matching what is being spoken:
- geo_map:      Per-pixel Phong-shaded 3D Earth globe + 208-country flag-filled satellite map,
                glowing white borders, pulsing red radar rings, curved arcs & context-accurate
                aircraft/ship/missile icons (ONLY when aviation/naval/missile terms are spoken!).
- market_3d:    3D perspective financial floor grid + live animated glowing red/emerald market
                crash/surge curve + live telemetry pulse orb (for economy/money/stocks/billions).
- tech_3d:      True 3D perspective-projected rotating dual-wireframe core + orbiting rings +
                pulsing neural data nodes (for AI/chips/tech/cyber/space/science).
- evidence_3d:  Dark-glass classified dossier brief with live animated red highlighter sweep
                across the exact spoken quote/fact (for court/law/scandal/leaks/documents).
- cinema_media: Full-bleed 60fps Ken-Burns cinema footage/photo with subtle parallax & clean
                frosted-glass World Talk Brief live badge.

Supports 1.5x-2.0x Lanczos supersampling, 60fps continuous motion, 9:16 Shorts & 16:9 Long-Form,
and 100% World Talk Brief branding (zero third-party logos or credits).
"""

from __future__ import annotations

import math
import re
from functools import lru_cache
from pathlib import Path
from typing import Optional

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

from .satellite_map import fetch_satellite_basemap
from .world_atlas import load_world_polygons, lookup_gazetteer

# ---------------------------------------------------------------------------
# Brand Colors (World Talk Brief Dynamic 3D Cinema Palette)
# ---------------------------------------------------------------------------
WTB_RED = (239, 68, 68)
WTB_RED_GLOW = (220, 38, 38)
WTB_GREEN = (34, 197, 94)
WTB_CYAN = (56, 189, 248)
WTB_AMBER = (250, 204, 21)
WTB_OCEAN_DEEP = (6, 18, 34)
WTB_OCEAN_MID = (12, 36, 66)
WTB_LAND_BASE = (28, 46, 68)
WHITE = (255, 255, 255)
INK = (4, 9, 18)

_BOLD_FONTS = [
    "/usr/share/fonts/opentype/inter/InterDisplay-ExtraBold.otf",
    "/usr/share/fonts/truetype/inter/Inter-Bold.ttf",
    "/usr/share/fonts/opentype/inter/Inter-Bold.otf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]
_REG_FONTS = [
    "/usr/share/fonts/truetype/inter/Inter-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
]


def _ease_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def _ease_out_back(x: float) -> float:
    x = max(0.0, min(1.0, x))
    c1, c3 = 1.70158, 2.70158
    return 1.0 + c3 * ((x - 1.0) ** 3) + c1 * ((x - 1.0) ** 2)


@lru_cache(maxsize=96)
def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = _BOLD_FONTS if bold else _REG_FONTS
    for fp in candidates:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, max(10, int(size)))
            except Exception:
                pass
    return ImageFont.load_default()


# ---------------------------------------------------------------------------
# Built-in Geopolitical Coordinate & Country Matcher (70+ accurate entries)
# ---------------------------------------------------------------------------
GEO_GAZETTEER = {
    "UNITED STATES": {"name": "UNITED STATES", "country": "UNITED STATES", "lat": 39.8, "lon": -98.5},
    "USA": {"name": "UNITED STATES", "country": "UNITED STATES", "lat": 39.8, "lon": -98.5},
    "U.S.": {"name": "UNITED STATES", "country": "UNITED STATES", "lat": 39.8, "lon": -98.5},
    "AMERICA": {"name": "UNITED STATES", "country": "UNITED STATES", "lat": 39.8, "lon": -98.5},
    "WASHINGTON": {"name": "WASHINGTON", "country": "UNITED STATES", "lat": 38.9, "lon": -77.0},
    "PENTAGON": {"name": "WASHINGTON", "country": "UNITED STATES", "lat": 38.87, "lon": -77.06},
    "FLORIDA": {"name": "FLORIDA", "country": "UNITED STATES", "lat": 27.9, "lon": -81.7},
    "MIAMI": {"name": "MIAMI", "country": "UNITED STATES", "lat": 25.76, "lon": -80.19},
    "TEXAS": {"name": "TEXAS", "country": "UNITED STATES", "lat": 31.0, "lon": -99.9},
    "CALIFORNIA": {"name": "CALIFORNIA", "country": "UNITED STATES", "lat": 36.7, "lon": -119.4},
    "NEW YORK": {"name": "NEW YORK", "country": "UNITED STATES", "lat": 40.71, "lon": -74.0},
    "CUBA": {"name": "CUBA", "country": "CUBA", "lat": 21.5, "lon": -77.8},
    "HAVANA": {"name": "HAVANA", "country": "CUBA", "lat": 23.11, "lon": -82.36},
    "CANADA": {"name": "CANADA", "country": "CANADA", "lat": 56.1, "lon": -106.3},
    "MEXICO": {"name": "MEXICO", "country": "MEXICO", "lat": 23.6, "lon": -102.5},
    "VENEZUELA": {"name": "VENEZUELA", "country": "VENEZUELA", "lat": 6.4, "lon": -66.6},
    "BRAZIL": {"name": "BRAZIL", "country": "BRAZIL", "lat": -14.2, "lon": -51.9},
    "BOLIVIA": {"name": "BOLIVIA", "country": "BOLIVIA", "lat": -16.5, "lon": -64.7},
    "LA PAZ": {"name": "LA PAZ", "country": "BOLIVIA", "lat": -16.5, "lon": -68.1},
    "ARGENTINA": {"name": "ARGENTINA", "country": "ARGENTINA", "lat": -38.4, "lon": -63.6},
    "COLOMBIA": {"name": "COLOMBIA", "country": "COLOMBIA", "lat": 4.6, "lon": -74.3},
    "PANAMA": {"name": "PANAMA", "country": "PANAMA", "lat": 8.5, "lon": -80.8},
    "GREENLAND": {"name": "GREENLAND", "country": "GREENLAND", "lat": 71.7, "lon": -42.6},
    "UKRAINE": {"name": "UKRAINE", "country": "UKRAINE", "lat": 48.4, "lon": 31.2},
    "KYIV": {"name": "KYIV", "country": "UKRAINE", "lat": 50.45, "lon": 30.52},
    "RUSSIA": {"name": "RUSSIA", "country": "RUSSIA", "lat": 61.5, "lon": 95.0},
    "MOSCOW": {"name": "MOSCOW", "country": "RUSSIA", "lat": 55.75, "lon": 37.62},
    "MOLDOVA": {"name": "MOLDOVA", "country": "MOLDOVA", "lat": 47.4, "lon": 28.4},
    "BELARUS": {"name": "BELARUS", "country": "BELARUS", "lat": 53.7, "lon": 27.9},
    "POLAND": {"name": "POLAND", "country": "POLAND", "lat": 51.9, "lon": 19.1},
    "GERMANY": {"name": "GERMANY", "country": "GERMANY", "lat": 51.2, "lon": 10.4},
    "BERLIN": {"name": "BERLIN", "country": "GERMANY", "lat": 52.52, "lon": 13.4},
    "FRANCE": {"name": "FRANCE", "country": "FRANCE", "lat": 46.2, "lon": 2.2},
    "PARIS": {"name": "PARIS", "country": "FRANCE", "lat": 48.85, "lon": 2.35},
    "UNITED KINGDOM": {"name": "UNITED KINGDOM", "country": "UNITED KINGDOM", "lat": 55.3, "lon": -3.4},
    "BRITAIN": {"name": "UNITED KINGDOM", "country": "UNITED KINGDOM", "lat": 55.3, "lon": -3.4},
    "LONDON": {"name": "LONDON", "country": "UNITED KINGDOM", "lat": 51.5, "lon": -0.12},
    "ITALY": {"name": "ITALY", "country": "ITALY", "lat": 41.9, "lon": 12.6},
    "SPAIN": {"name": "SPAIN", "country": "SPAIN", "lat": 40.4, "lon": -3.7},
    "TURKEY": {"name": "TURKEY", "country": "TURKEY", "lat": 38.9, "lon": 35.2},
    "ANKARA": {"name": "ANKARA", "country": "TURKEY", "lat": 39.93, "lon": 32.85},
    "ISRAEL": {"name": "ISRAEL", "country": "ISRAEL", "lat": 31.05, "lon": 34.85},
    "TEL AVIV": {"name": "TEL AVIV", "country": "ISRAEL", "lat": 32.08, "lon": 34.78},
    "JERUSALEM": {"name": "JERUSALEM", "country": "ISRAEL", "lat": 31.77, "lon": 35.21},
    "GAZA": {"name": "GAZA", "country": "ISRAEL", "lat": 31.5, "lon": 34.47},
    "LEBANON": {"name": "LEBANON", "country": "LEBANON", "lat": 33.85, "lon": 35.86},
    "BEIRUT": {"name": "BEIRUT", "country": "LEBANON", "lat": 33.89, "lon": 35.5},
    "SYRIA": {"name": "SYRIA", "country": "SYRIA", "lat": 34.8, "lon": 39.0},
    "DAMASCUS": {"name": "DAMASCUS", "country": "SYRIA", "lat": 33.51, "lon": 36.29},
    "JORDAN": {"name": "JORDAN", "country": "JORDAN", "lat": 30.6, "lon": 36.2},
    "IRAQ": {"name": "IRAQ", "country": "IRAQ", "lat": 33.2, "lon": 43.7},
    "BAGHDAD": {"name": "BAGHDAD", "country": "IRAQ", "lat": 33.31, "lon": 44.36},
    "IRAN": {"name": "IRAN", "country": "IRAN", "lat": 32.4, "lon": 53.7},
    "TEHRAN": {"name": "TEHRAN", "country": "IRAN", "lat": 35.69, "lon": 51.39},
    "SAUDI ARABIA": {"name": "SAUDI ARABIA", "country": "SAUDI ARABIA", "lat": 23.9, "lon": 45.1},
    "RIYADH": {"name": "RIYADH", "country": "SAUDI ARABIA", "lat": 24.71, "lon": 46.68},
    "YEMEN": {"name": "YEMEN", "country": "YEMEN", "lat": 15.6, "lon": 48.5},
    "SANAA": {"name": "SANAA", "country": "YEMEN", "lat": 15.37, "lon": 44.19},
    "UAE": {"name": "UAE", "country": "UNITED ARAB EMIRATES", "lat": 23.4, "lon": 53.8},
    "DUBAI": {"name": "DUBAI", "country": "UNITED ARAB EMIRATES", "lat": 25.2, "lon": 55.27},
    "QATAR": {"name": "QATAR", "country": "QATAR", "lat": 25.35, "lon": 51.18},
    "EGYPT": {"name": "EGYPT", "country": "EGYPT", "lat": 26.8, "lon": 30.8},
    "CAIRO": {"name": "CAIRO", "country": "EGYPT", "lat": 30.04, "lon": 31.24},
    "CAMEROON": {"name": "CAMEROON", "country": "CAMEROON", "lat": 7.37, "lon": 12.35},
    "NIGERIA": {"name": "NIGERIA", "country": "NIGERIA", "lat": 9.08, "lon": 8.68},
    "SOUTH AFRICA": {"name": "SOUTH AFRICA", "country": "SOUTH AFRICA", "lat": -30.56, "lon": 22.94},
    "SUDAN": {"name": "SUDAN", "country": "SUDAN", "lat": 12.86, "lon": 30.22},
    "INDIA": {"name": "INDIA", "country": "INDIA", "lat": 20.6, "lon": 79.0},
    "NEW DELHI": {"name": "NEW DELHI", "country": "INDIA", "lat": 28.61, "lon": 77.21},
    "KASHMIR": {"name": "KASHMIR", "country": "INDIA", "lat": 34.08, "lon": 74.8},
    "PAKISTAN": {"name": "PAKISTAN", "country": "PAKISTAN", "lat": 30.38, "lon": 69.35},
    "AFGHANISTAN": {"name": "AFGHANISTAN", "country": "AFGHANISTAN", "lat": 33.94, "lon": 67.71},
    "CHINA": {"name": "CHINA", "country": "CHINA", "lat": 35.86, "lon": 104.2},
    "BEIJING": {"name": "BEIJING", "country": "CHINA", "lat": 39.9, "lon": 116.4},
    "TAIWAN": {"name": "TAIWAN", "country": "TAIWAN", "lat": 23.7, "lon": 120.96},
    "TAIPEI": {"name": "TAIPEI", "country": "TAIWAN", "lat": 25.03, "lon": 121.56},
    "JAPAN": {"name": "JAPAN", "country": "JAPAN", "lat": 36.2, "lon": 138.25},
    "TOKYO": {"name": "TOKYO", "country": "JAPAN", "lat": 35.68, "lon": 139.69},
    "SOUTH KOREA": {"name": "SOUTH KOREA", "country": "SOUTH KOREA", "lat": 35.91, "lon": 127.77},
    "SEOUL": {"name": "SEOUL", "country": "SOUTH KOREA", "lat": 37.57, "lon": 126.98},
    "NORTH KOREA": {"name": "NORTH KOREA", "country": "NORTH KOREA", "lat": 40.34, "lon": 127.51},
    "PHILIPPINES": {"name": "PHILIPPINES", "country": "PHILIPPINES", "lat": 12.88, "lon": 121.77},
    "SINGAPORE": {"name": "SINGAPORE", "country": "SINGAPORE", "lat": 1.35, "lon": 103.82},
    "AUSTRALIA": {"name": "AUSTRALIA", "country": "AUSTRALIA", "lat": -25.27, "lon": 133.78},
    "INDONESIA": {"name": "INDONESIA", "country": "INDONESIA", "lat": -0.79, "lon": 113.92},
}


def detect_places_from_text(
    text: str,
    existing_places: Optional[list] = None,
    max_places: int = 3,
    allow_fallback: bool = True,
) -> list:
    """Finds accurate geopolitical coordinates from existing places or spoken text."""
    results = []
    seen = set()

    for pl in existing_places or []:
        if isinstance(pl, dict) and pl.get("lat") is not None and pl.get("lon") is not None:
            key = str(pl.get("country") or pl.get("name") or "").upper()
            if key and key not in seen:
                results.append({
                    "name": str(pl.get("name") or key).upper(),
                    "country": str(pl.get("country") or key).upper(),
                    "lat": float(pl["lat"]),
                    "lon": float(pl["lon"]),
                })
                seen.add(key)

    up = (text or "").upper()
    for alias in sorted(GEO_GAZETTEER.keys(), key=len, reverse=True):
        if len(results) >= max_places:
            break
        if re.search(rf"(?<![A-Z]){re.escape(alias)}(?![A-Z])", up):
            entry = GEO_GAZETTEER[alias]
            if entry["country"] not in seen or entry["name"] not in seen:
                results.append(dict(entry))
                seen.add(entry["name"])
                seen.add(entry["country"])

    if not results:
        for token in re.findall(r"\b[A-Z][a-z]{3,}\b", text or ""):
            gz = lookup_gazetteer(token)
            if gz and gz.get("lat") is not None and gz.get("lon") is not None:
                results.append({
                    "name": str(gz.get("name") or token).upper(),
                    "country": str(gz.get("country") or token).upper(),
                    "lat": float(gz["lat"]),
                    "lon": float(gz["lon"]),
                })
                break

    if not results and allow_fallback:
        results = [dict(GEO_GAZETTEER["UNITED STATES"]), dict(GEO_GAZETTEER["UKRAINE"])]
    return results[:max_places]


def detect_vehicle_kind(text: str) -> str:
    """Returns plane/ship/missile ONLY when actually mentioned in narration; otherwise 'none' (clean luminous arc)."""
    low = (text or "").lower()
    if any(k in low for k in ("ship", "navy", "naval", "fleet", "carrier", "submarine", "vessel", "tanker", "strait", "warship")):
        return "ship"
    if any(k in low for k in ("missile", "rocket", "strike", "drone", "ballistic", "intercept", "launch", "bomb", "airstrike")):
        return "missile"
    if any(k in low for k in ("plane", "aircraft", "jet", "flight", "airspace", "fighter", "bomber", "refuelling", "refueling", "air force", "kc-135")):
        return "plane"
    if any(k in low for k in ("hurricane", "cyclone", "typhoon", "storm", "blizzard", "tornado", "monsoon", "flood")):
        return "storm"
    return "none"


# ---------------------------------------------------------------------------
# Dynamic Sentence-Level Visual Classifier & Segment Splitter
# ---------------------------------------------------------------------------
_MARKET_KW = (
    "$", "billion", "million", "trillion", "stock", "market", "shares", "economy",
    "inflation", "interest rate", "fed", "tariff", "gdp", "revenue", "profit", "loss",
    "crash", "surge", "plunge", "price", "oil", "gold", "crypto", "bitcoin", "bank",
    "debt", "tax", "wall street", "nasdaq", "s&p", "valuation", "earnings", "invest",
)
_TECH_KW = (
    "ai", "artificial intelligence", "chip", "chips", "nvidia", "gpu", "semiconductor",
    "apple", "google", "openai", "meta", "microsoft", "tesla", "spacex", "rocket",
    "orbit", "satellite", "quantum", "cyber", "hack", "algorithm", "software", "robot",
    "data center", "server", "model", "mars", "nasa", "moon", "science", "pixel", "iphone",
)
_EVIDENCE_KW = (
    "leaked memo", "unsealed dossier", "court filing", "classified document",
    "declassified file", "indictment", "subpoena", "whistleblower memo", "epstein files",
)
_CRISIS_WEATHER_KW = (
    "earthquake", "wildfire", "hurricane", "cyclone", "typhoon", "flood", "tsunami",
    "volcano", "blackout", "power grid", "heatwave", "drought", "blizzard", "tornado",
    "disaster", "emergency", "evacuation", "storm", "climate", "energy crisis", "pipeline",
)
_HEALTH_BIO_KW = (
    "hospital", "vaccine", "virus", "pandemic", "disease", "cancer", "medicine", "drug",
    "fda", "world health organization", "doctor", "patient", "health", "biotech", "dna", "gene", "clinical trial",
    "food", "farming", "soybeans", "wheat", "agriculture", "harvest", "famine", "nutrition",
)
_CYBER_GUARD_KW = (
    "hack", "hacker", "hackers", "hacking", "iphone", "malware", "exploit", "cyber",
    "spyware", "ransomware", "zero-day", "zeroday", "software", "device", "devices",
    "smartphone", "ios", "android", "browser", "phishing", "trojan", "botnet", "account", "accounts",
)
_NETWORK_FLOW_KW = (
    "supply chain", "sanctions", "alliance", "network", "smuggling", "cartel", "trafficking",
    "shipping", "ports", "exports", "imports", "retaliate", "coalition", "diplomatic",
    "influence", "lobbying", "funding", "subsidy", "pipeline", "corridor", "embargo", "trade war",
)
_BEARISH_KW = (
    "crash", "drop", "plunge", "lost", "loss", "fall", "fell", "down", "wipe",
    "collapse", "debt", "deficit", "cut", "decline", "sink", "tumble", "recession",
)
_COMPARE_KW = (
    " vs ", " versus ", " compared to ", " outpaces ", " rivals ", " rival ",
    " overtaking ", " beats ", " battle between ", " showdown ",
)
_SPACE_SCI_KW = (
    "nasa", "spacex", "mars", "moon", "asteroid", "planet", "galaxy", "space",
    "fusion", "nuclear", "solar", "discovery",
    "physics", "telescope", "astronaut", "starship", "lunar", "orbit", "satellite",
)
_POLL_KW = (
    "vote", "votes", "election", "poll", "polls", "approval", "majority",
    "senate", "congress", "seats", "survey", "population", "refugees",
    "immigrants", "voters", "demographics", "ballot", "referendum",
)
_TIMELINE_KW = (
    "years ago", "months later", "hours later", "days later", "timeline",
    "history", "since 20", "decade", "overnight", "by 2030", "by 2028",
    "first,", "then,", "finally,", "back in 20", "in 202", "in 201",
)


def classify_sentence_visual(text: str, existing_places: Optional[list] = None, force_kind: str = "") -> dict:
    """Dynamically chooses the exact 3D visual mode for ANY sentence across ANY topic."""
    low = (text or "").lower()
    places = detect_places_from_text(text, existing_places=existing_places, max_places=3, allow_fallback=False)

    # Explicit globe visual kind always uses geo_map
    if force_kind == "globe":
        if not places:
            places = detect_places_from_text(text, existing_places=existing_places, max_places=3, allow_fallback=True)
        return {
            "mode": "geo_map",
            "places": places,
            "vehicle": detect_vehicle_kind(text),
            "dashed": any(k in low for k in ("unconfirmed", "alleged", "reportedly", "claimed", "disputed")),
            "bearish": False,
        }

    m_score = sum(1 for k in _MARKET_KW if k in low) + (1 if re.search(r"\$\d", low) else 0)
    t_score = sum(1 for k in _TECH_KW if re.search(rf"(?<![a-z]){re.escape(k)}(?![a-z])", low))
    e_score = sum(1 for k in _EVIDENCE_KW if re.search(rf"(?<![a-z]){re.escape(k)}(?![a-z])", low))
    s_score = sum(1 for k in _SPACE_SCI_KW if re.search(rf"(?<![a-z]){re.escape(k)}(?![a-z])", low))
    p_score = sum(1 for k in _POLL_KW if re.search(rf"(?<![a-z]){re.escape(k)}(?![a-z])", low)) + (1 if "%" in low and any(k in low for k in _POLL_KW) else 0)
    tl_score = sum(1 for k in _TIMELINE_KW if k in low) + (1 if re.search(r"\b(19|20)\d{2}\b", low) else 0)
    g_score = len(places) * 2 + (1 if detect_vehicle_kind(text) != "none" else 0)

    is_cyber_ctx = any(re.search(rf"(?<![a-z]){re.escape(k)}(?![a-z])", low) for k in _CYBER_GUARD_KW)
    if any(k in f" {low} " for k in _COMPARE_KW):
        return {"mode": "compare_3d", "places": places, "vehicle": "none", "dashed": False, "bearish": False}
    if is_cyber_ctx and g_score < 2 and m_score < 2:
        return {"mode": "tech_3d", "places": places, "vehicle": "none", "dashed": False, "bearish": False}
    if s_score >= 1 and s_score >= max(m_score, e_score, g_score):
        return {"mode": "space_science_3d", "places": places, "vehicle": "none", "dashed": False, "bearish": False}
    if p_score >= 1 and p_score >= max(m_score, t_score, g_score):
        return {"mode": "election_poll_3d", "places": places, "vehicle": "none", "dashed": False, "bearish": False}
    if g_score >= 2 and g_score >= max(m_score, t_score, e_score):
        return {
            "mode": "geo_map",
            "places": places,
            "vehicle": detect_vehicle_kind(text),
            "dashed": any(k in low for k in ("unconfirmed", "alleged", "reportedly", "claimed", "disputed")),
            "bearish": False,
        }
    if m_score >= 2 and m_score >= max(t_score, e_score):
        return {"mode": "market_3d", "places": places, "vehicle": "none", "dashed": False, "bearish": any(k in low for k in _BEARISH_KW)}
    if t_score >= 1 and t_score >= e_score:
        return {"mode": "tech_3d", "places": places, "vehicle": "none", "dashed": False, "bearish": False}
    if e_score >= 1:
        return {"mode": "evidence_3d", "places": places, "vehicle": "none", "dashed": False, "bearish": False}
    cw_score = sum(1 for k in _CRISIS_WEATHER_KW if k in low)
    hb_score = sum(1 for k in _HEALTH_BIO_KW if re.search(rf"(?<![a-z]){re.escape(k)}(?![a-z])", low))
    nf_score = sum(1 for k in _NETWORK_FLOW_KW if k in low)
    if cw_score >= 1 and cw_score >= max(hb_score, nf_score):
        return {"mode": "crisis_weather_3d", "places": places, "vehicle": "storm", "dashed": False, "bearish": True}
    if hb_score >= 1 and hb_score >= nf_score and not is_cyber_ctx:
        return {"mode": "health_bio_3d", "places": places, "vehicle": "none", "dashed": False, "bearish": False}
    if nf_score >= 1:
        return {"mode": "network_flow_3d", "places": places, "vehicle": "none", "dashed": False, "bearish": False}
    if tl_score >= 1:
        return {"mode": "timeline_3d", "places": places, "vehicle": "none", "dashed": False, "bearish": False}
    if places:
        return {
            "mode": "geo_map",
            "places": places,
            "vehicle": detect_vehicle_kind(text),
            "dashed": any(k in low for k in ("unconfirmed", "alleged", "reportedly", "claimed", "disputed")),
            "bearish": False,
        }
    return {
        "mode": "cinema_media",
        "places": [],
        "vehicle": "none",
        "dashed": False,
        "bearish": False,
    }


def split_beat_into_visual_segments(
    narration: str,
    duration: float,
    existing_places: Optional[list] = None,
    force_kind: str = "",
) -> list[dict]:
    """Splits a beat's narration into timed sentence/clause segments so visuals dynamically switch as words are spoken."""
    raw = (narration or "").strip()
    if not raw:
        info = classify_sentence_visual("", existing_places=existing_places, force_kind=force_kind)
        return [{"start": 0.0, "end": max(0.5, duration), "text": "", **info}]

    # Split on sentence punctuation; if one long sentence (>16 words), split on comma/em-dash so visuals never stall
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", raw) if p.strip()]
    if len(parts) == 1 and len(raw.split()) >= 15:
        sub = [p.strip() for p in re.split(r"(?:,|—|;|\bbut\b|\bwhile\b|\band now\b)", raw, maxsplit=1) if p.strip()]
        if len(sub) == 2 and len(sub[0].split()) >= 5 and len(sub[1].split()) >= 5:
            parts = sub

    # Merge tiny trailing fragments (<4 words) into the previous sentence
    merged = []
    for p in parts:
        if merged and len(p.split()) < 4:
            merged[-1] = merged[-1] + " " + p
        else:
            merged.append(p)
    parts = merged[:3]

    total_words = max(1, sum(len(p.split()) for p in parts))
    segs = []
    cursor = 0.0
    for idx, p in enumerate(parts):
        frac = len(p.split()) / float(total_words)
        seg_dur = max(1.2, duration * frac) if idx < len(parts) - 1 else max(0.4, duration - cursor)
        end_t = duration if idx == len(parts) - 1 else min(duration - 0.4, cursor + seg_dur)
        info = classify_sentence_visual(p, existing_places=existing_places if idx == 0 else None, force_kind=force_kind if idx == 0 else "")
        segs.append({"start": cursor, "end": end_t, "text": p, **info})
        cursor = end_t
    return segs


# ---------------------------------------------------------------------------
# Procedural Crisp National Flag Texture Generator (35+ key flags)
# ---------------------------------------------------------------------------
def _make_stripes(w: int, h: int, colors: list[tuple], horizontal: bool = True) -> Image.Image:
    im = Image.new("RGB", (w, h), colors[0])
    d = ImageDraw.Draw(im)
    n = len(colors)
    for i, c in enumerate(colors):
        if horizontal:
            d.rectangle((0, int(h * i / n), w, int(h * (i + 1) / n)), fill=c)
        else:
            d.rectangle((int(w * i / n), 0, int(w * (i + 1) / n), h), fill=c)
    return im


def _apply_flag_3d_lighting(im: Image.Image) -> Image.Image:
    arr = np.asarray(im, dtype=np.float32)
    h, w = arr.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    nx = (xx / max(1.0, w - 1)) * 2.0 - 1.0
    ny = (yy / max(1.0, h - 1)) * 2.0 - 1.0
    shade = 1.02 - 0.14 * (nx * 0.55 + ny * 0.65) - 0.08 * (nx * nx + ny * ny)
    shade = np.clip(shade, 0.72, 1.08)[..., None]
    out = np.clip(arr * shade, 0, 255).astype(np.uint8)
    return Image.fromarray(out, mode="RGB")


@lru_cache(maxsize=96)
def get_flag_texture(country_name: str, w: int = 320, h: int = 200) -> Image.Image:
    c = (country_name or "").upper().strip()
    aliases = {
        "UNITED STATES OF AMERICA": "UNITED STATES",
        "USA": "UNITED STATES",
        "AMERICA": "UNITED STATES",
        "RUSSIAN FEDERATION": "RUSSIA",
        "ISLAMIC REPUBLIC OF IRAN": "IRAN",
        "BRITAIN": "UNITED KINGDOM",
        "UK": "UNITED KINGDOM",
        "UAE": "UNITED ARAB EMIRATES",
    }
    c = aliases.get(c, c)

    if c == "UNITED STATES":
        im = _make_stripes(w, h, [(178, 34, 52), WHITE] * 6 + [(178, 34, 52)], True)
        d = ImageDraw.Draw(im)
        cw, ch = int(w * 0.42), int(h * 0.54)
        d.rectangle((0, 0, cw, ch), fill=(60, 59, 110))
        sr = max(2, int(min(cw, ch) * 0.032))
        for r in range(5):
            for col in range(6):
                sx = int(cw * (col + 0.5) / 6)
                sy = int(ch * (r + 0.5) / 5)
                d.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=WHITE)
        return _apply_flag_3d_lighting(im)
    if c == "CUBA":
        im = _make_stripes(w, h, [(0, 42, 143), WHITE, (0, 42, 143), WHITE, (0, 42, 143)], True)
        d = ImageDraw.Draw(im)
        d.polygon([(0, 0), (int(w * 0.42), h // 2), (0, h)], fill=(207, 20, 43))
        cx, cy = int(w * 0.14), h // 2
        sr = max(6, int(min(w, h) * 0.06))
        d.ellipse((cx - sr, cy - sr, cx + sr, cy + sr), fill=WHITE)
        return _apply_flag_3d_lighting(im)
    if c == "UKRAINE":
        return _apply_flag_3d_lighting(_make_stripes(w, h, [(0, 87, 183), (255, 215, 0)], True))
    if c == "RUSSIA":
        return _apply_flag_3d_lighting(_make_stripes(w, h, [WHITE, (0, 57, 166), (213, 43, 30)], True))
    if c == "GERMANY":
        return _apply_flag_3d_lighting(_make_stripes(w, h, [(14, 14, 14), (221, 0, 0), (255, 206, 0)], True))
    if c == "FRANCE":
        return _apply_flag_3d_lighting(_make_stripes(w, h, [(0, 85, 164), WHITE, (239, 65, 53)], False))
    if c == "ITALY":
        return _apply_flag_3d_lighting(_make_stripes(w, h, [(0, 146, 70), WHITE, (206, 43, 55)], False))
    if c == "POLAND":
        return _apply_flag_3d_lighting(_make_stripes(w, h, [WHITE, (220, 20, 60)], True))
    if c == "IRAN":
        im = _make_stripes(w, h, [(35, 159, 64), WHITE, (218, 0, 0)], True)
        r = max(8, int(min(w, h) * 0.08))
        ImageDraw.Draw(im).ellipse((w // 2 - r, h // 2 - r, w // 2 + r, h // 2 + r), outline=(218, 0, 0), width=max(3, r // 3))
        return _apply_flag_3d_lighting(im)
    if c == "IRAQ":
        im = _make_stripes(w, h, [(206, 17, 38), WHITE, (15, 15, 15)], True)
        ImageDraw.Draw(im).rectangle((int(w * 0.36), int(h * 0.44), int(w * 0.64), int(h * 0.56)), fill=(0, 122, 61))
        return _apply_flag_3d_lighting(im)
    if c == "YEMEN":
        return _apply_flag_3d_lighting(_make_stripes(w, h, [(206, 17, 38), WHITE, (15, 15, 15)], True))
    if c == "SYRIA":
        im = _make_stripes(w, h, [(206, 17, 38), WHITE, (15, 15, 15)], True)
        d = ImageDraw.Draw(im)
        r = max(6, int(min(w, h) * 0.045))
        for sx in (int(w * 0.36), int(w * 0.64)):
            d.ellipse((sx - r, h // 2 - r, sx + r, h // 2 + r), fill=(0, 122, 61))
        return _apply_flag_3d_lighting(im)
    if c == "ISRAEL":
        im = Image.new("RGB", (w, h), WHITE)
        d = ImageDraw.Draw(im)
        d.rectangle((0, int(h * 0.14), w, int(h * 0.28)), fill=(0, 56, 184))
        d.rectangle((0, int(h * 0.72), w, int(h * 0.86)), fill=(0, 56, 184))
        cx, cy, r = w // 2, h // 2, int(min(w, h) * 0.19)
        sw = max(3, int(min(w, h) * 0.025))
        d.polygon([(cx, cy - r), (cx - int(r * 0.87), cy + r // 2), (cx + int(r * 0.87), cy + r // 2)], outline=(0, 56, 184), width=sw)
        d.polygon([(cx, cy + r), (cx - int(r * 0.87), cy - r // 2), (cx + int(r * 0.87), cy - r // 2)], outline=(0, 56, 184), width=sw)
        return _apply_flag_3d_lighting(im)
    if c == "LEBANON":
        im = _make_stripes(w, h, [(237, 28, 36), WHITE, WHITE, (237, 28, 36)], True)
        cx, cy = w // 2, h // 2
        r = max(12, int(min(w, h) * 0.14))
        ImageDraw.Draw(im).polygon([(cx, cy - r), (cx - int(r * 0.85), cy + int(r * 0.7)), (cx + int(r * 0.85), cy + int(r * 0.7))], fill=(0, 166, 81))
        return _apply_flag_3d_lighting(im)
    if c == "SAUDI ARABIA":
        im = Image.new("RGB", (w, h), (0, 108, 53))
        d = ImageDraw.Draw(im)
        d.rectangle((int(w * 0.24), int(h * 0.42), int(w * 0.76), int(h * 0.50)), fill=WHITE)
        d.rectangle((int(w * 0.26), int(h * 0.58), int(w * 0.74), int(h * 0.62)), fill=WHITE)
        return _apply_flag_3d_lighting(im)
    if c == "INDIA":
        im = _make_stripes(w, h, [(255, 153, 51), WHITE, (19, 136, 8)], True)
        r = max(10, int(min(w, h) * 0.10))
        ImageDraw.Draw(im).ellipse((w // 2 - r, h // 2 - r, w // 2 + r, h // 2 + r), outline=(0, 0, 128), width=max(3, r // 4))
        return _apply_flag_3d_lighting(im)
    if c == "PAKISTAN":
        im = Image.new("RGB", (w, h), (1, 65, 28))
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, int(w * 0.26), h), fill=WHITE)
        d.ellipse((int(w * 0.50), int(h * 0.28), int(w * 0.74), int(h * 0.72)), fill=WHITE)
        d.ellipse((int(w * 0.55), int(h * 0.25), int(w * 0.79), int(h * 0.69)), fill=(1, 65, 28))
        return _apply_flag_3d_lighting(im)
    if c == "CHINA":
        im = Image.new("RGB", (w, h), (222, 41, 16))
        d = ImageDraw.Draw(im)
        d.ellipse((int(w * 0.14), int(h * 0.18), int(w * 0.30), int(h * 0.42)), fill=(255, 222, 0))
        for px, py in [(0.36, 0.16), (0.40, 0.26), (0.39, 0.38), (0.34, 0.46)]:
            d.ellipse((int(w * px) - 5, int(h * py) - 5, int(w * px) + 5, int(h * py) + 5), fill=(255, 222, 0))
        return _apply_flag_3d_lighting(im)
    if c == "TAIWAN":
        im = Image.new("RGB", (w, h), (254, 0, 0))
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, w // 2, h // 2), fill=(0, 0, 149))
        r = max(10, int(min(w, h) * 0.10))
        d.ellipse((w // 4 - r, h // 4 - r, w // 4 + r, h // 4 + r), fill=WHITE)
        return _apply_flag_3d_lighting(im)
    if c == "JAPAN":
        im = Image.new("RGB", (w, h), WHITE)
        r = int(min(w, h) * 0.28)
        ImageDraw.Draw(im).ellipse((w // 2 - r, h // 2 - r, w // 2 + r, h // 2 + r), fill=(188, 0, 45))
        return _apply_flag_3d_lighting(im)
    if c == "BOLIVIA":
        return _apply_flag_3d_lighting(_make_stripes(w, h, [(213, 43, 30), (249, 227, 0), (0, 121, 52)], True))
    if c == "CAMEROON":
        im = _make_stripes(w, h, [(0, 122, 94), (206, 17, 38), (252, 209, 22)], False)
        r = max(8, int(min(w, h) * 0.07))
        ImageDraw.Draw(im).ellipse((w // 2 - r, h // 2 - r, w // 2 + r, h // 2 + r), fill=(252, 209, 22))
        return _apply_flag_3d_lighting(im)
    if c == "MOLDOVA":
        return _apply_flag_3d_lighting(_make_stripes(w, h, [(0, 70, 174), (255, 210, 0), (204, 9, 47)], False))
    if c == "UNITED KINGDOM":
        im = Image.new("RGB", (w, h), (1, 33, 105))
        d = ImageDraw.Draw(im)
        d.line((0, 0, w, h), fill=WHITE, width=max(14, w // 14))
        d.line((w, 0, 0, h), fill=WHITE, width=max(14, w // 14))
        d.line((0, 0, w, h), fill=(200, 16, 46), width=max(7, w // 28))
        d.line((w, 0, 0, h), fill=(200, 16, 46), width=max(7, w // 28))
        d.rectangle((w // 2 - max(12, w // 18), 0, w // 2 + max(12, w // 18), h), fill=WHITE)
        d.rectangle((0, h // 2 - max(12, h // 12), w, h // 2 + max(12, h // 12)), fill=WHITE)
        d.rectangle((w // 2 - max(7, w // 28), 0, w // 2 + max(7, w // 28), h), fill=(200, 16, 46))
        d.rectangle((0, h // 2 - max(7, h // 20), w, h // 2 + max(7, h // 20)), fill=(200, 16, 46))
        return _apply_flag_3d_lighting(im)
    if c == "TURKEY":
        im = Image.new("RGB", (w, h), (227, 10, 23))
        d = ImageDraw.Draw(im)
        d.ellipse((int(w * 0.28), int(h * 0.26), int(w * 0.56), int(h * 0.74)), fill=WHITE)
        d.ellipse((int(w * 0.34), int(h * 0.30), int(w * 0.60), int(h * 0.70)), fill=(227, 10, 23))
        return _apply_flag_3d_lighting(im)
    if c == "EGYPT":
        return _apply_flag_3d_lighting(_make_stripes(w, h, [(206, 17, 38), WHITE, (15, 15, 15)], True))
    if c == "VENEZUELA":
        return _apply_flag_3d_lighting(_make_stripes(w, h, [(252, 209, 22), (0, 56, 147), (206, 17, 38)], True))
    if c == "BRAZIL":
        im = Image.new("RGB", (w, h), (0, 156, 59))
        d = ImageDraw.Draw(im)
        d.polygon([(w // 2, int(h * 0.14)), (int(w * 0.86), h // 2), (w // 2, int(h * 0.86)), (int(w * 0.14), h // 2)], fill=(255, 223, 0))
        r = int(min(w, h) * 0.16)
        d.ellipse((w // 2 - r, h // 2 - r, w // 2 + r, h // 2 + r), fill=(0, 39, 118))
        return _apply_flag_3d_lighting(im)
    if c == "CANADA":
        im = _make_stripes(w, h, [(255, 0, 0), WHITE, WHITE, (255, 0, 0)], False)
        ImageDraw.Draw(im).polygon([(w // 2, int(h * 0.24)), (int(w * 0.60), h // 2), (w // 2, int(h * 0.74)), (int(w * 0.40), h // 2)], fill=(255, 0, 0))
        return _apply_flag_3d_lighting(im)
    if c == "MEXICO":
        return _apply_flag_3d_lighting(_make_stripes(w, h, [(0, 104, 71), WHITE, (206, 17, 38)], False))
    if c == "UNITED ARAB EMIRATES":
        im = _make_stripes(w, h, [(0, 115, 47), WHITE, (15, 15, 15)], True)
        ImageDraw.Draw(im).rectangle((0, 0, int(w * 0.26), h), fill=(255, 0, 0))
        return _apply_flag_3d_lighting(im)
    if c == "JORDAN":
        im = _make_stripes(w, h, [(15, 15, 15), WHITE, (0, 122, 61)], True)
        ImageDraw.Draw(im).polygon([(0, 0), (int(w * 0.42), h // 2), (0, h)], fill=(206, 17, 38))
        return _apply_flag_3d_lighting(im)
    if c == "QATAR":
        im = Image.new("RGB", (w, h), (138, 21, 56))
        ImageDraw.Draw(im).rectangle((0, 0, int(w * 0.30), h), fill=WHITE)
        return _apply_flag_3d_lighting(im)
    if c == "SOUTH KOREA":
        im = Image.new("RGB", (w, h), WHITE)
        d = ImageDraw.Draw(im)
        r = int(min(w, h) * 0.24)
        d.pieslice((w // 2 - r, h // 2 - r, w // 2 + r, h // 2 + r), 180, 360, fill=(205, 46, 58))
        d.pieslice((w // 2 - r, h // 2 - r, w // 2 + r, h // 2 + r), 0, 180, fill=(0, 71, 160))
        return _apply_flag_3d_lighting(im)
    if c == "AUSTRALIA":
        im = Image.new("RGB", (w, h), (0, 0, 139))
        d = ImageDraw.Draw(im)
        d.ellipse((int(w * 0.70), int(h * 0.25), int(w * 0.78), int(h * 0.35)), fill=WHITE)
        d.ellipse((int(w * 0.65), int(h * 0.55), int(w * 0.73), int(h * 0.65)), fill=WHITE)
        return _apply_flag_3d_lighting(im)

    im = Image.new("RGB", (w, h), (185, 38, 44))
    ImageDraw.Draw(im).rectangle((0, 0, w, h // 4), fill=(220, 62, 68))
    return _apply_flag_3d_lighting(im)


def _paste_flag_into_polygon(base_rgba: Image.Image, rings_px: list[list[tuple[float, float]]], country_name: str, glow_border: bool = True, border_scale: float = 1.0) -> None:
    all_pts = [pt for ring in rings_px if len(ring) >= 3 for pt in ring]
    if not all_pts:
        return
    xs = [p[0] for p in all_pts]
    ys = [p[1] for p in all_pts]
    w, h = base_rgba.size
    x1 = max(0, int(math.floor(min(xs))) - int(10 * border_scale))
    y1 = max(0, int(math.floor(min(ys))) - int(10 * border_scale))
    x2 = min(w, int(math.ceil(max(xs))) + int(10 * border_scale))
    y2 = min(h, int(math.ceil(max(ys))) + int(10 * border_scale))
    bw, bh = x2 - x1, y2 - y1
    if bw < 6 or bh < 6:
        return

    mask = Image.new("L", (bw, bh), 0)
    md = ImageDraw.Draw(mask)
    for ring in rings_px:
        if len(ring) >= 3:
            md.polygon([(px - x1, py - y1) for px, py in ring], fill=236)

    flag = get_flag_texture(country_name, 320, 200).resize((bw, bh), Image.Resampling.BILINEAR)
    if glow_border:
        shadow = mask.filter(ImageFilter.GaussianBlur(radius=max(4, int(6 * border_scale))))
        shadow_layer = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
        shadow_layer.paste((0, 0, 0, 200), (0, 0), shadow)
        base_rgba.alpha_composite(shadow_layer, (x1 + int(3 * border_scale), y1 + int(5 * border_scale)))

    flag_rgba = flag.convert("RGBA")
    flag_rgba.putalpha(mask)
    base_rgba.alpha_composite(flag_rgba, (x1, y1))

    if glow_border:
        edge_local = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
        ed = ImageDraw.Draw(edge_local)
        gw = max(5, int(8 * border_scale))
        sw = max(2, int(3.2 * border_scale))
        for ring in rings_px:
            if len(ring) >= 3:
                shifted = [(px - x1, py - y1) for px, py in ring]
                ed.line(shifted + [shifted[0]], fill=(255, 255, 255, 120), width=gw)
        base_rgba.alpha_composite(edge_local.filter(ImageFilter.GaussianBlur(radius=max(2, int(3 * border_scale)))), (x1, y1))
        bd = ImageDraw.Draw(base_rgba)
        for ring in rings_px:
            if len(ring) >= 3:
                bd.line(list(ring) + [ring[0]], fill=(255, 255, 255, 252), width=sw)


# ---------------------------------------------------------------------------
# Animated Vector Vehicle Icon OR Clean Luminous Pulse Orb Along Arc
# ---------------------------------------------------------------------------
def _draw_arc_head(layer: Image.Image, x: float, y: float, angle_rad: float, kind: str = "none", scale: float = 1.0) -> None:
    if kind == "none":
        d = ImageDraw.Draw(layer)
        r1 = int(12 * scale)
        r2 = int(6 * scale)
        d.ellipse((x - r1, y - r1, x + r1, y + r1), fill=(*WTB_RED, 165))
        d.ellipse((x - r2, y - r2, x + r2, y + r2), fill=(*WHITE, 255))
        return

    sz = max(44, int(58 * scale))
    icon = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    d = ImageDraw.Draw(icon)
    c = sz / 2.0
    u = sz / 48.0

    if kind == "ship":
        hull = [(c - 16 * u, c + 4 * u), (c + 18 * u, c + 4 * u), (c + 13 * u, c + 10 * u), (c - 13 * u, c + 10 * u)]
        deck = [(c - 8 * u, c - 4 * u), (c + 5 * u, c - 4 * u), (c + 7 * u, c + 4 * u), (c - 9 * u, c + 4 * u)]
        mast = [(c - 2 * u, c - 11 * u), (c + 1 * u, c - 11 * u), (c + 1 * u, c - 4 * u), (c - 2 * u, c - 4 * u)]
        d.polygon(hull, fill=(255, 255, 255, 255), outline=(15, 23, 42, 220))
        d.polygon(deck, fill=(235, 242, 255, 255))
        d.polygon(mast, fill=(*WTB_RED, 255))
        rot_deg = 0.0
    elif kind == "missile":
        body = [
            (c + 18 * u, c), (c + 6 * u, c - 4.5 * u), (c - 13 * u, c - 4.5 * u),
            (c - 18 * u, c - 9 * u), (c - 14 * u, c), (c - 18 * u, c + 9 * u),
            (c - 13 * u, c + 4.5 * u), (c + 6 * u, c + 4.5 * u),
        ]
        d.polygon(body, fill=(*WTB_RED, 255), outline=(255, 255, 255, 255))
        rot_deg = -math.degrees(angle_rad)
    else:
        plane = [
            (c + 19 * u, c), (c + 9 * u, c - 3 * u), (c - 1 * u, c - 17 * u), (c - 6 * u, c - 17 * u),
            (c - 1 * u, c - 3 * u), (c - 12 * u, c - 2.5 * u), (c - 17 * u, c - 9 * u), (c - 20 * u, c - 9 * u),
            (c - 16 * u, c), (c - 20 * u, c + 9 * u), (c - 17 * u, c + 9 * u), (c - 12 * u, c + 2.5 * u),
            (c - 1 * u, c + 3 * u), (c - 6 * u, c + 17 * u), (c - 1 * u, c + 17 * u), (c + 9 * u, c + 3 * u),
        ]
        d.polygon(plane, fill=(255, 255, 255, 255), outline=(10, 15, 26, 200))
        rot_deg = -math.degrees(angle_rad)

    rot = icon.rotate(rot_deg, resample=Image.Resampling.BICUBIC, expand=True)
    glow = Image.new("RGBA", rot.size, (0, 0, 0, 0))
    glow.paste((*WTB_RED, 165), (0, 0), rot.split()[-1])
    glow = glow.filter(ImageFilter.GaussianBlur(radius=max(3, int(4 * scale))))
    px, py = int(x - rot.width / 2), int(y - rot.height / 2)
    layer.alpha_composite(glow, (px, py))
    layer.alpha_composite(rot, (px, py))


# ---------------------------------------------------------------------------
# 1) GEO_MAP: Phong 3D Earth Globe & Flag-Filled Satellite Regional Map
# ---------------------------------------------------------------------------
@lru_cache(maxsize=12)
def _starfield_bg(w: int, h: int) -> Image.Image:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx = (xx - w * 0.5) / max(1.0, w * 0.65)
    dy = (yy - h * 0.52) / max(1.0, h * 0.65)
    neb = np.exp(-(dx * dx + dy * dy) * 2.2)
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    arr[..., 0] = np.clip(4 + neb * 10, 0, 255).astype(np.uint8)
    arr[..., 1] = np.clip(9 + neb * 24, 0, 255).astype(np.uint8)
    arr[..., 2] = np.clip(18 + neb * 48, 0, 255).astype(np.uint8)
    im = Image.fromarray(arr, mode="RGB")
    d = ImageDraw.Draw(im)
    seed = 1337
    count = max(180, (w * h) // 9500)
    for i in range(count):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        sx = seed % w
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        sy = seed % h
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        br = 110 + (seed % 145)
        r = 1 if i % 11 else 2
        d.ellipse((sx - r, sy - r, sx + r, sy + r), fill=(br, br, min(255, br + 20)))
    return im


@lru_cache(maxsize=16)
def _phong_earth_base(w: int, h: int, cx_i: int, cy_i: int, r_i: int) -> tuple[Image.Image, Image.Image, Image.Image]:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx - cx_i) / max(1.0, float(r_i))
    ny = (yy - cy_i) / max(1.0, float(r_i))
    r2 = nx * nx + ny * ny
    inside = r2 <= 1.0
    nz = np.sqrt(np.clip(1.0 - r2, 0.0, 1.0))

    lx, ly, lz = -0.38, -0.32, 0.868
    diff = np.clip(nx * lx + ny * ly + nz * lz, 0.0, 1.0)
    hx, hy, hz = -0.20, -0.17, 0.965
    spec = np.power(np.clip(nx * hx + ny * hy + nz * hz, 0.0, 1.0), 18.0)
    fresnel = np.power(np.clip(1.0 - nz, 0.0, 1.0), 3.4)

    ocean = np.zeros((h, w, 4), dtype=np.uint8)
    ocean[..., 0] = np.clip(5.0 + 20.0 * diff + 28.0 * spec + 65.0 * fresnel, 0, 255).astype(np.uint8)
    ocean[..., 1] = np.clip(16.0 + 48.0 * diff + 52.0 * spec + 155.0 * fresnel, 0, 255).astype(np.uint8)
    ocean[..., 2] = np.clip(34.0 + 88.0 * diff + 72.0 * spec + 225.0 * fresnel, 0, 255).astype(np.uint8)
    ocean[..., 3] = np.where(inside, 255, 0).astype(np.uint8)

    dist = np.sqrt(r2) * r_i
    sphere_mask = Image.fromarray(np.clip((r_i - dist + 0.8) * 180.0, 0, 255).astype(np.uint8), mode="L")

    halo_falloff = np.exp(-np.clip(dist - r_i * 0.97, 0.0, None) / max(8.0, r_i * 0.095))
    halo_arr = np.zeros((h, w, 4), dtype=np.uint8)
    halo_arr[..., 0], halo_arr[..., 1], halo_arr[..., 2] = 56, 185, 255
    halo_arr[..., 3] = np.clip(np.where(dist >= r_i * 0.94, halo_falloff * 145.0, 0.0), 0, 255).astype(np.uint8)
    return Image.fromarray(ocean, mode="RGBA"), Image.fromarray(halo_arr, mode="RGBA"), sphere_mask



def _biome_land_color(ring: list[tuple[float, float]]) -> tuple[int, int, int, int]:
    """Returns realistic NASA Blue-Marble biome land shading by latitude (polar ice, temperate forest, desert ochre, tropical emerald)."""
    if not ring:
        return (42, 74, 62, 245)
    avg_lat = sum(abs(pt[0]) for pt in ring[::max(1, len(ring) // 8)]) / max(1, len(ring[::max(1, len(ring) // 8)]))
    avg_lon = sum(pt[1] for pt in ring[::max(1, len(ring) // 8)]) / max(1, len(ring[::max(1, len(ring) // 8)]))
    if avg_lat >= 64.0:
        return (188, 206, 222, 242)  # Polar ice / Greenland / Arctic
    if 14.0 <= avg_lat <= 33.0 and (-18.0 <= avg_lon <= 65.0 or 112.0 <= avg_lon <= 155.0):
        return (132, 114, 82, 242)   # Sahara / Arabia / Outback warm desert ochre
    if avg_lat <= 14.0:
        return (34, 88, 56, 245)     # Tropical lush emerald
    return (46, 84, 66, 244)         # Temperate forest sage-emerald


@lru_cache(maxsize=8)
def _vignette_mask(w: int, h: int) -> Image.Image:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx / max(1.0, w - 1)) * 2.0 - 1.0
    ny = (yy / max(1.0, h - 1)) * 2.0 - 1.0
    r2 = np.clip(nx * nx * 0.85 + ny * ny * 0.85, 0.0, 2.0)
    alpha = np.clip((r2 - 0.55) * 105.0, 0.0, 128.0).astype(np.uint8)
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    arr[..., 3] = alpha
    return Image.fromarray(arr, mode="RGBA")


def apply_cinema_grade(im: Image.Image) -> Image.Image:
    """V134 Filmic 30fps Cinema Grade: subtle highlight bloom/halation, micro-contrast, rich color depth, and theatrical vignette."""
    from PIL import ImageChops, ImageEnhance
    rgb = im.convert("RGB")
    w, h = rgb.size
    # Soft 1/4-res optical highlight bloom (gives 3D arcs, radar sweeps & red stats an After Effects cinema glow)
    small = rgb.resize((max(16, w // 4), max(16, h // 4)), Image.Resampling.BILINEAR)
    bright = small.point(lambda p: max(0, (p - 175) * 2))
    glow = bright.filter(ImageFilter.GaussianBlur(radius=6)).resize((w, h), Image.Resampling.BILINEAR)
    rgb = ImageChops.screen(rgb, ImageEnhance.Brightness(glow).enhance(0.28))
    rgb = ImageEnhance.Contrast(rgb).enhance(1.06)
    rgb = ImageEnhance.Color(rgb).enhance(1.07)
    rgb = ImageEnhance.Sharpness(rgb).enhance(1.10)
    return Image.alpha_composite(rgb.convert("RGBA"), _vignette_mask(w, h)).convert("RGB")


def _ortho_project(lat: float, lon: float, lat0: float, lon0: float, cx: float, cy: float, radius: float):
    phi, lam = math.radians(lat), math.radians(lon)
    phi0, lam0 = math.radians(lat0), math.radians(lon0)
    cos_c = math.sin(phi0) * math.sin(phi) + math.cos(phi0) * math.cos(phi) * math.cos(lam - lam0)
    x = cx + radius * math.cos(phi) * math.sin(lam - lam0)
    y = cy - radius * (math.cos(phi0) * math.sin(phi) - math.sin(phi0) * math.cos(phi) * math.cos(lam - lam0))
    return x, y, cos_c


def _draw_great_circle_arc_3d(layer, p1, p2, lat0, lon0, cx, cy, radius, prog, color=WHITE, dashed=False, vehicle="none", scale=1.0):
    n = 56
    pts = []
    lat1, lon1 = math.radians(p1["lat"]), math.radians(p1["lon"])
    lat2, lon2 = math.radians(p2["lat"]), math.radians(p2["lon"])
    v1 = (math.cos(lat1) * math.cos(lon1), math.cos(lat1) * math.sin(lon1), math.sin(lat1))
    v2 = (math.cos(lat2) * math.cos(lon2), math.cos(lat2) * math.sin(lon2), math.sin(lat2))
    dot = max(-1.0, min(1.0, v1[0] * v2[0] + v1[1] * v2[1] + v1[2] * v2[2]))
    omega = math.acos(dot)
    max_i = max(2, int(n * max(0.05, min(1.0, prog))))
    for i in range(max_i + 1):
        u = i / float(n)
        if omega < 1e-4:
            vx, vy, vz = v1
        else:
            s1 = math.sin((1.0 - u) * omega) / math.sin(omega)
            s2 = math.sin(u * omega) / math.sin(omega)
            vx, vy, vz = s1 * v1[0] + s2 * v2[0], s1 * v1[1] + s2 * v2[1], s1 * v1[2] + s2 * v2[2]
        lat = math.degrees(math.asin(max(-1.0, min(1.0, vz))))
        lon = math.degrees(math.atan2(vy, vx))
        loft = 1.0 + 0.14 * math.sin(math.pi * u)
        px, py, z = _ortho_project(lat, lon, lat0, lon0, cx, cy, radius * loft)
        if z > -0.15:
            pts.append((px, py))

    if len(pts) < 2:
        return
    glow = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    gd, d = ImageDraw.Draw(glow), ImageDraw.Draw(layer)
    gw, sw = max(6, int(10 * scale)), max(3, int(4 * scale))
    if dashed:
        for i in range(0, len(pts) - 1, 2):
            gd.line((pts[i], pts[i + 1]), fill=(*color, 130), width=gw)
            d.line((pts[i], pts[i + 1]), fill=(*color, 250), width=sw)
    else:
        gd.line(pts, fill=(*color, 150), width=gw)
        d.line(pts, fill=(*color, 255), width=sw)
    layer.alpha_composite(glow.filter(ImageFilter.GaussianBlur(radius=max(2, int(3.5 * scale)))))
    hx, hy = pts[-1]
    prev_x, prev_y = pts[max(0, len(pts) - 3)]
    _draw_arc_head(layer, hx, hy, math.atan2(hy - prev_y, hx - prev_x), kind=vehicle, scale=scale)


def render_3d_globe_frame(w: int, h: int, places: list, t: float, dur: float = 5.0, cold_open: bool = False, vehicle: str = "none", supersample: float = 1.0) -> Image.Image:
    ss = max(1.0, min(2.0, float(supersample)))
    rw, rh = int(round(w * ss)), int(round(h * ss))
    bg = _starfield_bg(rw, rh).convert("RGBA")
    is_portrait = rh > rw
    cx = rw * 0.5
    cy = rh * (0.58 if is_portrait and cold_open else (0.50 if is_portrait else 0.52))
    radius = min(rw, rh) * (0.43 if is_portrait else 0.41)

    prog = _ease_out_cubic(t / max(0.5, dur))
    p1 = places[0] if places else GEO_GAZETTEER["UNITED STATES"]
    p2 = places[1] if len(places) > 1 else None

    if cold_open:
        lat0, lon0 = 22.0 + 6.0 * prog, -35.0 + 28.0 * prog
    elif p2:
        lat0 = p1["lat"] * (1.0 - 0.55 * prog) + p2["lat"] * (0.55 * prog)
        lon0 = p1["lon"] * (1.0 - 0.55 * prog) + p2["lon"] * (0.55 * prog)
    else:
        lat0, lon0 = p1["lat"], p1["lon"] - 10.0 + 18.0 * prog

    ocean_base, halo, sphere_mask = _phong_earth_base(rw, rh, int(round(cx)), int(round(cy)), int(round(radius)))
    bg.alpha_composite(halo)
    ocean = ocean_base.copy()
    od = ImageDraw.Draw(ocean)

    for glat in range(-60, 75, 30):
        pts = []
        for glon in range(-180, 185, 5):
            px, py, z = _ortho_project(glat, glon, lat0, lon0, cx, cy, radius)
            if z > 0.02:
                pts.append((px, py))
            elif len(pts) > 1:
                od.line(pts, fill=(115, 195, 250, 34), width=max(1, int(ss)))
                pts = []
        if len(pts) > 1:
            od.line(pts, fill=(115, 195, 250, 34), width=max(1, int(ss)))

    polys = load_world_polygons()
    target_countries = {str(p.get("country", "")).upper() for p in places if p.get("country")}
    target_rings_by_country = {}
    for cname, rings in polys.items():
        if cname.startswith("ISO_") or cname == "_LOADED":
            continue
        is_target = cname in target_countries
        step = 1 if (is_target or ss > 1.1) else 2
        for ring in rings:
            proj = []
            vis = 0
            for lat, lon in ring[::step]:
                px, py, z = _ortho_project(lat, lon, lat0, lon0, cx, cy, radius)
                if z > -0.02:
                    vis += 1
                    proj.append((px, py))
            if vis >= 3 and len(proj) >= 3:
                if is_target:
                    target_rings_by_country.setdefault(cname, []).append(proj)
                else:
                    od.polygon(proj, fill=_biome_land_color(ring), outline=(145, 205, 238, 175))

    for cname, rings_px in target_rings_by_country.items():
        _paste_flag_into_polygon(ocean, rings_px, cname, glow_border=True, border_scale=ss)

    ocean.putalpha(sphere_mask)
    bg.alpha_composite(ocean)

    arc_layer = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    if p2:
        _draw_great_circle_arc_3d(arc_layer, p1, p2, lat0, lon0, cx, cy, radius, prog=min(1.0, prog * 1.25), color=WHITE, vehicle=vehicle, scale=ss)
    elif cold_open:
        _draw_great_circle_arc_3d(arc_layer, GEO_GAZETTEER["UNITED STATES"], GEO_GAZETTEER["UKRAINE"], lat0, lon0, cx, cy, radius, prog=min(1.0, 0.25 + prog * 0.9), color=WHITE, vehicle="none", scale=ss)
    bg.alpha_composite(arc_layer)

    ld = ImageDraw.Draw(bg)
    f_lbl = _load_font(int((26 if is_portrait else 22) * (min(rw, rh) / 1080.0)), bold=True)
    pulse = 0.5 + 0.5 * math.sin(t * 6.5)
    placed_labels = []
    for pl in places[:3]:
        px, py, z = _ortho_project(pl["lat"], pl["lon"], lat0, lon0, cx, cy, radius)
        if z > 0.08:
            r1, r2, cr = int((12 + 22 * pulse) * ss), int((6 + 11 * (1.0 - pulse)) * ss), max(5, int(6 * ss))
            ld.ellipse((px - r1, py - r1, px + r1, py + r1), outline=(*WTB_RED, 225), width=max(2, int(3 * ss)))
            ld.ellipse((px - r2, py - r2, px + r2, py + r2), outline=(*WHITE, 215), width=max(2, int(2 * ss)))
            ld.ellipse((px - cr, py - cr, px + cr, py + cr), fill=(*WTB_RED, 255), outline=(*WHITE, 255), width=max(2, int(2 * ss)))
            if not cold_open:
                lbl = str(pl.get("name") or pl.get("country") or "").upper()
                if lbl:
                    tw = ld.textlength(lbl, font=f_lbl)
                    lx, ly = px - tw / 2, py - int(46 * ss)
                    for px0, py0, pw0 in placed_labels:
                        if abs(lx - px0) < (tw + pw0) * 0.58 and abs(ly - py0) < int(32 * ss):
                            ly = py0 - int(36 * ss)
                    placed_labels.append((lx, ly, tw))
                    o = max(2, int(2.5 * ss))
                    for ox, oy in [(-o, -o), (o, -o), (-o, o), (o, o)]:
                        ld.text((lx + ox, ly + oy), lbl, font=f_lbl, fill=(0, 0, 0, 230))
                    ld.text((lx, ly), lbl, font=f_lbl, fill=(*WHITE, 255))

    out = bg.convert("RGB")
    return out.resize((w, h), Image.Resampling.LANCZOS) if ss > 1.01 else out


def _draw_curved_route_2d(layer, p1_xy, p2_xy, prog, color=WHITE, dashed=False, vehicle="none", scale=1.0):
    x1, y1 = p1_xy
    x2, y2 = p2_xy
    mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
    dx, dy = x2 - x1, y2 - y1
    dist = math.hypot(dx, dy)
    if dist < 8:
        return
    nx, ny = -dy / dist, dx / dist
    lift = min(155.0 * scale, dist * 0.24)
    cx, cy = mx + nx * lift, my + ny * lift

    steps = 48
    max_s = max(2, int(steps * max(0.05, min(1.0, prog))))
    pts = [((1 - i / steps) ** 2 * x1 + 2 * (1 - i / steps) * (i / steps) * cx + (i / steps) ** 2 * x2,
            (1 - i / steps) ** 2 * y1 + 2 * (1 - i / steps) * (i / steps) * cy + (i / steps) ** 2 * y2)
           for i in range(max_s + 1)]

    glow = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    gd, d = ImageDraw.Draw(glow), ImageDraw.Draw(layer)
    gw, sw = max(6, int(10 * scale)), max(3, int(4 * scale))
    if dashed:
        for i in range(0, len(pts) - 1, 2):
            gd.line((pts[i], pts[i + 1]), fill=(*color, 130), width=gw)
            d.line((pts[i], pts[i + 1]), fill=(*color, 250), width=sw)
    else:
        gd.line(pts, fill=(*color, 145), width=gw)
        d.line(pts, fill=(*color, 255), width=sw)
    layer.alpha_composite(glow.filter(ImageFilter.GaussianBlur(radius=max(2, int(3.5 * scale)))))
    hx, hy = pts[-1]
    prev_x, prev_y = pts[max(0, len(pts) - 3)]
    _draw_arc_head(layer, hx, hy, math.atan2(hy - prev_y, hx - prev_x), kind=vehicle, scale=scale)

    if dashed and len(pts) >= 6:
        mid_x, mid_y = pts[len(pts) // 2]
        f_nc = _load_font(int(20 * scale), bold=True)
        txt = "NOT CONFIRMED"
        tw = d.textlength(txt, font=f_nc)
        bw, bh = tw + int(24 * scale), int(34 * scale)
        bx, by = mid_x - bw / 2, mid_y - bh - int(12 * scale)
        d.rounded_rectangle((bx, by, bx + bw, by + bh), radius=int(8 * scale), fill=(120, 18, 24, 228), outline=(*WTB_RED, 245), width=2)
        d.text((bx + int(12 * scale), by + int(6 * scale)), txt, font=f_nc, fill=(*WHITE, 255))


def render_regional_map_frame(w: int, h: int, places: list, t: float, dur: float = 5.0, sat_cache: Optional[dict] = None, dashed_arc: bool = False, vehicle: str = "none", supersample: float = 1.0) -> Image.Image:
    ss = max(1.0, min(2.0, float(supersample)))
    rw, rh = int(round(w * ss)), int(round(h * ss))
    is_portrait = rh > rw
    places = places or [GEO_GAZETTEER["UNITED STATES"]]
    polys_pre = load_world_polygons()
    target_c_pre = {str(p.get("country", "")).upper() for p in places if p.get("country")}
    lats, lons = [p["lat"] for p in places], [p["lon"] for p in places]
    # Include actual country polygon extent (clamped to main landmass near place) so large countries like US/Russia/China never over-zoom into a blurry flag wall!
    c_lats, c_lons = [], []
    for cname in target_c_pre:
        for ring in polys_pre.get(cname, []):
            for lt, ln in ring[::4]:
                if abs(lt - lats[0]) <= 32.0 and abs(ln - lons[0]) <= 55.0:
                    c_lats.append(lt)
                    c_lons.append(ln)
    all_lats = lats + c_lats
    all_lons = lons + c_lons
    mean_lat = (min(all_lats) + max(all_lats)) / 2.0 - (2.2 if is_portrait else 0.8)
    mean_lon = (min(all_lons) + max(all_lons)) / 2.0

    prog = _ease_out_cubic(t / max(0.5, dur))
    zoom = 1.0 + 0.08 * prog
    raw_lat_span = max(14.0, max(all_lats) - min(all_lats))
    raw_lon_span = max(22.0, max(all_lons) - min(all_lons))
    pad_mult = (1.65 if is_portrait else 1.85) / zoom
    span_lat = max(22.0, raw_lat_span * pad_mult)
    span_lon = max(32.0, raw_lon_span * pad_mult)

    cos_lat = max(0.35, math.cos(math.radians(mean_lat)))
    target_ratio = rw / max(1.0, rh)
    if (span_lon * cos_lat) / max(0.1, span_lat) < target_ratio:
        span_lon = (span_lat * target_ratio) / cos_lat
    else:
        span_lat = (span_lon * cos_lat) / target_ratio

    lat_min, lat_max = mean_lat - span_lat / 2.0, mean_lat + span_lat / 2.0
    lon_min, lon_max = mean_lon - span_lon / 2.0, mean_lon + span_lon / 2.0

    sat_img, sat_proj = (None, None)
    if sat_cache is not None:
        if "checked" not in sat_cache:
            sat_cache["checked"] = True
            try:
                sat_bounds_pts = list(places) + [
                    {"lat": max(-75.0, mean_lat - span_lat * 0.48), "lon": max(-175.0, mean_lon - span_lon * 0.48)},
                    {"lat": min(78.0, mean_lat + span_lat * 0.48), "lon": min(175.0, mean_lon + span_lon * 0.48)},
                ]
                sat_cache["img"], sat_cache["proj"] = fetch_satellite_basemap(sat_bounds_pts, w, h, cache_dir="cache/sat_tiles")
            except Exception:
                sat_cache["img"], sat_cache["proj"] = None, None
        sat_img, sat_proj = sat_cache.get("img"), sat_cache.get("proj")

    if sat_img is not None and sat_proj is not None:
        zw, zh = int(rw * zoom), int(rh * zoom)
        sat_z = sat_img.resize((zw, zh), Image.Resampling.LANCZOS)
        ox, oy = (zw - rw) // 2, (zh - rh) // 2
        base = sat_z.crop((ox, oy, ox + rw, oy + rh)).convert("RGBA")
        base.alpha_composite(Image.new("RGBA", (rw, rh), (5, 12, 24, 18)))
        def proj_fn(lat, lon):
            bx, by = sat_proj(lat, lon)
            return bx * ss * zoom - ox, by * ss * zoom - oy
    else:
        base = Image.new("RGBA", (rw, rh), (*WTB_OCEAN_MID, 255))
        bd = ImageDraw.Draw(base)
        grid_step = max(54, int(92 * (min(rw, rh) / 1080.0)))
        for gy in range(0, rh, grid_step):
            bd.line((0, gy, rw, gy), fill=(82, 152, 215, 34), width=max(1, int(ss)))
        for gx in range(0, rw, grid_step):
            bd.line((gx, 0, gx, rh), fill=(82, 152, 215, 34), width=max(1, int(ss)))
        def proj_fn(lat, lon):
            return (lon - lon_min) / max(0.01, lon_max - lon_min) * rw, rh - (lat - lat_min) / max(0.01, lat_max - lat_min) * rh

    polys = load_world_polygons()
    target_countries = {str(p.get("country", "")).upper() for p in places if p.get("country")}
    target_rings = {}
    ld = ImageDraw.Draw(base)
    for cname, rings in polys.items():
        if cname.startswith("ISO_") or cname == "_LOADED":
            continue
        is_target = cname in target_countries
        for ring in rings:
            if not any(lat_min - 28 <= lat <= lat_max + 28 and lon_min - 38 <= lon <= lon_max + 38 for lat, lon in ring[::2]):
                continue
            pts = [proj_fn(lat, lon) for lat, lon in ring]
            if len(pts) < 3:
                continue
            if is_target:
                target_rings.setdefault(cname, []).append(pts)
            elif sat_img is None:
                ld.polygon(pts, fill=_biome_land_color(ring), outline=(155, 212, 242, 195))
            else:
                ld.line(pts + [pts[0]], fill=(255, 255, 255, 62), width=max(1, int(ss)))

    # V130: 3D Extruded Country Flag Lift + Soft Ambient Drop Shadow (exact reference map depth!)
    if target_rings:
        sh_layer = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
        sh_d = ImageDraw.Draw(sh_layer)
        dx_s, dy_s = int(8 * ss), int(11 * ss)
        for rings_px in target_rings.values():
            for rpx in rings_px:
                if len(rpx) >= 3:
                    sh_d.polygon([(x + dx_s, y + dy_s) for x, y in rpx], fill=(0, 0, 0, 150))
        sh_layer = sh_layer.filter(ImageFilter.GaussianBlur(radius=max(3, int(6 * ss))))
        base.alpha_composite(sh_layer)
        # Crisp 3D extruded bevel rim
        bev_d = ImageDraw.Draw(base)
        bx_s, by_s = int(4 * ss), int(5 * ss)
        for rings_px in target_rings.values():
            for rpx in rings_px:
                if len(rpx) >= 3:
                    bev_d.polygon([(x + bx_s, y + by_s) for x, y in rpx], fill=(14, 20, 32, 215))

    for cname, rings_px in target_rings.items():
        _paste_flag_into_polygon(base, rings_px, cname, glow_border=True, border_scale=ss)

    if len(places) >= 2:
        arc_layer = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
        for i in range(len(places) - 1):
            _draw_curved_route_2d(arc_layer, proj_fn(places[i]["lat"], places[i]["lon"]), proj_fn(places[i + 1]["lat"], places[i + 1]["lon"]), prog=min(1.0, prog * 1.35), color=WHITE, dashed=dashed_arc, vehicle=vehicle, scale=ss)
        base.alpha_composite(arc_layer)

    pulse = 0.5 + 0.5 * math.sin(t * 6.5)
    f_lbl = _load_font(int((30 if is_portrait else 24) * (min(rw, rh) / 1080.0)), bold=True)
    od = ImageDraw.Draw(base)
    placed_labels = []
    for pl in places[:3]:
        px, py = proj_fn(pl["lat"], pl["lon"])
        if -40 * ss <= px <= rw + 40 * ss and -40 * ss <= py <= rh + 40 * ss:
            r1, r2, cr = int((16 + 30 * pulse) * ss), int((8 + 14 * (1.0 - pulse)) * ss), max(6, int(7 * ss))
            od.ellipse((px - r1, py - r1, px + r1, py + r1), outline=(*WTB_RED, 225), width=max(2, int(3 * ss)))
            od.ellipse((px - r2, py - r2, px + r2, py + r2), outline=(*WHITE, 220), width=max(2, int(2 * ss)))
            od.ellipse((px - cr, py - cr, px + cr, py + cr), fill=(*WTB_RED, 255), outline=(*WHITE, 255), width=max(2, int(2 * ss)))
            lbl = str(pl.get("name") or pl.get("country") or "").upper()
            if lbl:
                tw = od.textlength(lbl, font=f_lbl)
                lx = max(18 * ss, min(rw - tw - 18 * ss, px - tw / 2))
                ly = max(18 * ss, py - int(50 * ss))
                for px0, py0, pw0 in placed_labels:
                    if abs(lx - px0) < (tw + pw0) * 0.58 and abs(ly - py0) < int(36 * ss):
                        ly = py0 - int(40 * ss)
                placed_labels.append((lx, ly, tw))
                o = max(2, int(3 * ss))
                for ox, oy in [(-o, -o), (o, -o), (-o, o), (o, o), (0, o + 1)]:
                    od.text((lx + ox, ly + oy), lbl, font=f_lbl, fill=(0, 0, 0, 238))
                od.text((lx, ly), lbl, font=f_lbl, fill=(*WHITE, 255))

    # V130: Context-specific 3D map VFX (spinning white hurricane spiral for weather; pulsing red '?' for unconfirmed/mystery)
    if places and vehicle == "storm":
        sx, sy = proj_fn(places[0]["lat"], places[0]["lon"])
        sp_layer = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
        spd = ImageDraw.Draw(sp_layer)
        for arm in range(3):
            base_ang = t * 2.6 + arm * (2.0 * math.pi / 3.0)
            pts_arm = []
            for st in range(18):
                rad = (10 + st * 4.8) * ss
                ang = base_ang + st * 0.28
                pts_arm.append((sx + math.cos(ang) * rad, sy + math.sin(ang) * rad))
            if len(pts_arm) >= 2:
                spd.line(pts_arm, fill=(242, 248, 255, 195), width=max(3, int(6 * ss)))
        spd.ellipse((sx - 10 * ss, sy - 10 * ss, sx + 10 * ss, sy + 10 * ss), fill=(255, 255, 255, 230))
        sp_layer = sp_layer.filter(ImageFilter.GaussianBlur(radius=max(1, int(2 * ss))))
        base.alpha_composite(sp_layer)
    elif places and dashed_arc:
        qx, qy = proj_fn(places[0]["lat"], places[0]["lon"])
        f_q = _load_font(int(64 * ss * (0.94 + 0.08 * pulse)), bold=True)
        q_pos = (qx - int(58 * ss), qy - int(34 * ss))
        o = max(2, int(3 * ss))
        for ox, oy in [(-o, -o), (o, -o), (-o, o), (o, o)]:
            od.text((q_pos[0] + ox, q_pos[1] + oy), "?", font=f_q, fill=(0, 0, 0, 235))
        od.text(q_pos, "?", font=f_q, fill=(*WTB_RED, 255))

    out = base.convert("RGB")
    return out.resize((w, h), Image.Resampling.LANCZOS) if ss > 1.01 else out


# ---------------------------------------------------------------------------
# 2) MARKET_3D: Animated 3D Perspective Financial Chart & Live Telemetry Curve
# ---------------------------------------------------------------------------
def render_3d_market_chart_frame(
    w: int,
    h: int,
    t: float,
    dur: float = 3.5,
    bearish: bool = True,
    label: str = "MARKET IMPACT",
    supersample: float = 1.0,
) -> Image.Image:
    """Renders a sleek 3D perspective financial floor grid + animated glowing red/green live curve."""
    ss = max(1.0, min(2.0, float(supersample)))
    rw, rh = int(round(w * ss)), int(round(h * ss))
    is_portrait = rh > rw
    bg = _starfield_bg(rw, rh).convert("RGBA")
    layer = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    accent = WTB_RED if bearish else WTB_GREEN
    # 3D perspective receding horizon grid
    horizon_y = int(rh * (0.34 if is_portrait else 0.42))
    vp_x = rw * 0.5
    scroll = (t * 0.65) % 1.0
    for i in range(1, 12):
        depth = ((i - scroll) / 11.0) ** 1.75
        gy = int(horizon_y + (rh - horizon_y) * depth)
        alpha = int(18 + 62 * depth)
        d.line((0, gy, rw, gy), fill=(*accent, alpha), width=max(1, int(1.5 * ss)))
    for col in range(-8, 9):
        bx = vp_x + col * (rw * 0.22)
        d.line((vp_x, horizon_y, bx, rh), fill=(*accent, 34), width=max(1, int(1.5 * ss)))

    # Animated live curve (smooth ease-out drawing left-to-right + continuous micro-pulse)
    prog = _ease_out_cubic(min(1.0, t / max(0.8, dur * 0.72)))
    chart_x1, chart_x2 = int(rw * 0.08), int(rw * 0.92)
    chart_y1 = int(rh * (0.24 if is_portrait else 0.20))
    chart_y2 = int(rh * (0.50 if is_portrait else 0.66))
    n_pts = 44
    max_idx = max(2, int(n_pts * max(0.06, prog)))
    pts = []
    for i in range(max_idx + 1):
        u = i / float(n_pts)
        px = chart_x1 + (chart_x2 - chart_x1) * u
        wave = 0.09 * math.sin(u * 13.0 + 0.6) + 0.05 * math.cos(u * 23.0)
        trend = (0.18 + 0.68 * (u ** 1.45) + wave) if bearish else (0.84 - 0.68 * (u ** 1.25) + wave)
        py = chart_y1 + (chart_y2 - chart_y1) * max(0.04, min(0.96, trend))
        pts.append((px, py))

    # Glowing gradient fill beneath the curve
    if len(pts) >= 2:
        poly_pts = pts + [(pts[-1][0], chart_y2), (pts[0][0], chart_y2)]
        d.polygon(poly_pts, fill=(*accent, 42))
        glow = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
        ImageDraw.Draw(glow).line(pts, fill=(*accent, 175), width=max(8, int(14 * ss)))
        layer.alpha_composite(glow.filter(ImageFilter.GaussianBlur(radius=max(5, int(8 * ss)))))
        d.line(pts, fill=(*accent, 255), width=max(4, int(6 * ss)))
        d.line(pts, fill=(*WHITE, 210), width=max(2, int(2 * ss)))

        # Pulsing live tip orb
        hx, hy = pts[-1]
        pulse = 0.5 + 0.5 * math.sin(t * 8.0)
        r1 = int((14 + 18 * pulse) * ss)
        d.ellipse((hx - r1, hy - r1, hx + r1, hy + r1), outline=(*accent, 220), width=max(2, int(3 * ss)))
        r2 = max(6, int(8 * ss))
        d.ellipse((hx - r2, hy - r2, hx + r2, hy + r2), fill=(*WHITE, 255), outline=(*accent, 255), width=max(2, int(3 * ss)))

    # Crisp telemetry header pill
    f_tag = _load_font(int(22 * ss), bold=True)
    tag = f"{'▼' if bearish else '▲'}  {(label or 'MARKET IMPACT').upper()[:28]}"
    tw = d.textlength(tag, font=f_tag)
    tx, ty = int(rw * 0.08), chart_y1 - int(48 * ss)
    d.rounded_rectangle((tx, ty, tx + tw + int(28 * ss), ty + int(36 * ss)), radius=int(8 * ss), fill=(12, 18, 30, 215), outline=(*accent, 200), width=2)
    d.text((tx + int(14 * ss), ty + int(6 * ss)), tag, font=f_tag, fill=(*accent, 255))

    bg.alpha_composite(layer)
    out = bg.convert("RGB")
    return out.resize((w, h), Image.Resampling.LANCZOS) if ss > 1.01 else out


# ---------------------------------------------------------------------------
# 3) TECH_3D: True 3D Rotating Wireframe Core & Orbiting Neural Data Nodes
# ---------------------------------------------------------------------------
def _rot3d(x: float, y: float, z: float, ax: float, ay: float, az: float) -> tuple[float, float, float]:
    # Rotate around Y, X, Z
    cy, sy = math.cos(ay), math.sin(ay)
    x, z = x * cy + z * sy, -x * sy + z * cy
    cx, sx = math.cos(ax), math.sin(ax)
    y, z = y * cx - z * sx, y * sx + z * cx
    cz, sz = math.cos(az), math.sin(az)
    return x * cz - y * sz, x * sz + y * cz, z


def render_3d_tech_hologram_frame(
    w: int,
    h: int,
    t: float,
    dur: float = 3.5,
    label: str = "TECH & AI ANALYSIS",
    supersample: float = 1.0,
) -> Image.Image:
    """Renders a true 3D perspective-projected rotating dual-wireframe core + orbiting data rings."""
    ss = max(1.0, min(2.0, float(supersample)))
    rw, rh = int(round(w * ss)), int(round(h * ss))
    is_portrait = rh > rw
    bg = _starfield_bg(rw, rh).convert("RGBA")
    layer = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    glow = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    d, gd = ImageDraw.Draw(layer), ImageDraw.Draw(glow)

    cx = rw * 0.5
    cy = rh * (0.37 if is_portrait else 0.48)
    fov = min(rw, rh) * (0.46 if is_portrait else 0.52)

    def proj(x, y, z):
        zc = z + 3.4
        return cx + (x / zc) * fov, cy + (y / zc) * fov, zc

    # Outer rotating 3D octahedron + inner counter-rotating 3D cube
    ay = t * 0.95
    ax = 0.45 + 0.25 * math.sin(t * 0.7)
    az = t * 0.25

    cube_v = [(sx, sy, sz) for sx in (-0.72, 0.72) for sy in (-0.72, 0.72) for sz in (-0.72, 0.72)]
    cube_e = [(0, 1), (0, 2), (0, 4), (1, 3), (1, 5), (2, 3), (2, 6), (3, 7), (4, 5), (4, 6), (5, 7), (6, 7)]
    c_proj = [proj(*_rot3d(vx, vy, vz, ax, ay, az)) for vx, vy, vz in cube_v]
    for a, b in cube_e:
        pa, pb = c_proj[a], c_proj[b]
        gd.line((pa[0], pa[1], pb[0], pb[1]), fill=(*WTB_CYAN, 155), width=max(5, int(8 * ss)))
        d.line((pa[0], pa[1], pb[0], pb[1]), fill=(*WTB_CYAN, 235), width=max(2, int(3 * ss)))

    # Inner glowing red core cube counter-rotating
    inner_v = [(sx, sy, sz) for sx in (-0.38, 0.38) for sy in (-0.38, 0.38) for sz in (-0.38, 0.38)]
    i_proj = [proj(*_rot3d(vx, vy, vz, -ax * 1.2, -ay * 1.4, az)) for vx, vy, vz in inner_v]
    for a, b in cube_e:
        pa, pb = i_proj[a], i_proj[b]
        gd.line((pa[0], pa[1], pb[0], pb[1]), fill=(*WTB_RED, 165), width=max(4, int(7 * ss)))
        d.line((pa[0], pa[1], pb[0], pb[1]), fill=(*WTB_RED, 245), width=max(2, int(2.5 * ss)))

    # Two tilted 3D orbital rings with orbiting glowing data nodes
    for ring_tilt, r_rad, col in [(0.55, 1.38, WTB_CYAN), (-0.72, 1.18, WTB_RED)]:
        r_pts = []
        for k in range(49):
            ang = (k / 48.0) * math.tau
            rx, ry, rz = _rot3d(r_rad * math.cos(ang), 0.0, r_rad * math.sin(ang), ring_tilt, ay * 0.6, 0.2)
            px, py, _ = proj(rx, ry, rz)
            r_pts.append((px, py))
        d.line(r_pts, fill=(*col, 140), width=max(2, int(2.5 * ss)))
        node_idx = int((t * 16.0) % 48)
        nx, ny = r_pts[node_idx]
        nr = max(5, int(7 * ss))
        gd.ellipse((nx - nr * 2, ny - nr * 2, nx + nr * 2, ny + nr * 2), fill=(*col, 190))
        d.ellipse((nx - nr, ny - nr, nx + nr, ny + nr), fill=(*WHITE, 255))

    # Vertex nodes
    for px, py, _ in c_proj:
        nr = max(4, int(5 * ss))
        d.ellipse((px - nr, py - nr, px + nr, py + nr), fill=(*WHITE, 255), outline=(*WTB_CYAN, 255), width=2)

    bg.alpha_composite(glow.filter(ImageFilter.GaussianBlur(radius=max(5, int(8 * ss)))))
    bg.alpha_composite(layer)
    out = bg.convert("RGB")
    return out.resize((w, h), Image.Resampling.LANCZOS) if ss > 1.01 else out


# ---------------------------------------------------------------------------
# 4) EVIDENCE_3D: Classified Dossier Card + Live Animated Red Highlighter Sweep
# ---------------------------------------------------------------------------
def render_3d_evidence_board_frame(
    w: int,
    h: int,
    t: float,
    dur: float = 3.5,
    headline: str = "KEY RECORD",
    quote_text: str = "",
    supersample: float = 1.0,
) -> Image.Image:
    """Renders a sleek dark-glass dossier card with live animated red highlighter sweep across the spoken fact."""
    ss = max(1.0, min(2.0, float(supersample)))
    rw, rh = int(round(w * ss)), int(round(h * ss))
    is_portrait = rh > rw
    bg = _starfield_bg(rw, rh).convert("RGBA")
    layer = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    # Subtle forensic grid lines
    step = max(48, int(78 * ss))
    for gy in range(0, rh, step):
        d.line((0, gy, rw, gy), fill=(255, 255, 255, 14), width=1)
    for gx in range(0, rw, step):
        d.line((gx, 0, gx, rh), fill=(255, 255, 255, 14), width=1)

    enter = _ease_out_cubic(t / 0.35)
    cw = int(rw * (0.86 if is_portrait else 0.56))
    ch = int(rh * (0.26 if is_portrait else 0.44))
    cx = int((rw - cw) / 2.0) if is_portrait else int(rw * 0.40)
    cy = int(rh * (0.24 if is_portrait else 0.25)) + int((1.0 - enter) * 32 * ss)

    # Card shadow & dark glass panel
    sh = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((cx + 6, cy + 14, cx + cw + 6, cy + ch + 14), radius=int(20 * ss), fill=(0, 0, 0, 195))
    layer.alpha_composite(sh.filter(ImageFilter.GaussianBlur(radius=int(14 * ss))))
    d.rounded_rectangle((cx, cy, cx + cw, cy + ch), radius=int(18 * ss), fill=(12, 17, 28, 238), outline=(*WTB_RED, 190), width=max(2, int(2.5 * ss)))

    # Top classified header strip
    f_hdr = _load_font(int(20 * ss), bold=True)
    pulse_a = int(165 + 90 * (0.5 + 0.5 * math.sin(t * 7.0)))
    d.ellipse((cx + int(22 * ss), cy + int(20 * ss), cx + int(36 * ss), cy + int(34 * ss)), fill=(*WTB_RED, pulse_a))
    d.text((cx + int(48 * ss), cy + int(16 * ss)), f"WORLD TALK BRIEF  •  {(headline or 'KEY RECORD').upper()[:26]}", font=f_hdr, fill=(225, 235, 248, 240))
    d.line((cx + int(20 * ss), cy + int(52 * ss), cx + cw - int(20 * ss), cy + int(52 * ss)), fill=(255, 255, 255, 42), width=1)

    # Wrap spoken fact text into 3 crisp lines with animated red highlighter sweep on line 1-2
    f_body = _load_font(int((30 if is_portrait else 28) * ss), bold=True)
    words = (quote_text or headline or "").strip().split()
    lines, cur = [], []
    max_lw = cw - int(64 * ss)
    for wd in words[:22]:
        test = " ".join(cur + [wd])
        if cur and d.textlength(test, font=f_body) > max_lw:
            lines.append(" ".join(cur))
            cur = [wd]
        else:
            cur.append(wd)
    if cur:
        lines.append(" ".join(cur))
    lines = lines[:3]

    sweep = _ease_out_cubic(min(1.0, max(0.0, (t - 0.25) / max(0.6, dur * 0.45))))
    ty = cy + int(74 * ss)
    for li, ln in enumerate(lines):
        lw = d.textlength(ln, font=f_body)
        if li == 0 and sweep > 0.02:
            d.rounded_rectangle(
                (cx + int(28 * ss), ty - int(4 * ss), cx + int(28 * ss) + int((lw + 14 * ss) * sweep), ty + int(40 * ss)),
                radius=int(6 * ss),
                fill=(*WTB_RED, 135),
            )
        d.text((cx + int(34 * ss), ty), ln, font=f_body, fill=(*WHITE, 255))
        ty += int(52 * ss)

    bg.alpha_composite(layer)
    out = bg.convert("RGB")
    return out.resize((w, h), Image.Resampling.LANCZOS) if ss > 1.01 else out




# ---------------------------------------------------------------------------
# 5) COMPARE_3D: Head-to-Head Split VS Arena (Real Editor Broadcast Style)
# ---------------------------------------------------------------------------
def render_3d_compare_frame(
    w: int,
    h: int,
    t: float,
    dur: float = 3.5,
    headline: str = "HEAD TO HEAD",
    sentence: str = "",
    supersample: float = 1.0,
) -> Image.Image:
    """Renders a glowing 3D split-screen Versus Arena with animated energy divider & entity cards."""
    ss = max(1.0, min(2.0, float(supersample)))
    rw, rh = int(round(w * ss)), int(round(h * ss))
    is_portrait = rh > rw
    bg = _starfield_bg(rw, rh).convert("RGBA")
    layer = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    # Extract two contrasting sides cleanly from sentence or headline
    left_lbl, right_lbl = "SIDE A", "SIDE B"
    m = re.search(r"([A-Z][A-Za-z0-9\s]{1,18})\s+(?:vs\.?|versus|against|and|beats|outpaces)\s+([A-Z][A-Za-z0-9\s]{1,18})", sentence or headline or "")
    if m:
        left_lbl = m.group(1).strip().upper()[:16]
        right_lbl = m.group(2).strip().upper()[:16]
    else:
        caps = re.findall(r"\b[A-Z][a-zA-Z]{2,}\b", (sentence or headline or ""))
        uniq = []
        for c in caps:
            if c.upper() not in uniq and c.upper() not in {"THE", "THIS", "THAT", "NOW", "HOW", "WHY"}:
                uniq.append(c.upper())
        if len(uniq) >= 2:
            left_lbl, right_lbl = uniq[0][:16], uniq[1][:16]

    enter = _ease_out_cubic(t / 0.35)
    pad = int(rw * 0.06)
    gap = int(rw * 0.04)
    card_w = (rw - pad * 2 - gap) // 2
    card_h = int(rh * (0.21 if is_portrait else 0.36))
    cy = int(rh * (0.27 if is_portrait else 0.28))
    slide = int((1.0 - enter) * 45 * ss)

    # Left card (Cyan) & Right card (Red)
    lx1, rx1 = pad - slide, pad + card_w + gap + slide
    d.rounded_rectangle((lx1, cy, lx1 + card_w, cy + card_h), radius=int(18 * ss), fill=(10, 22, 42, 232), outline=(*WTB_CYAN, 225), width=max(2, int(3 * ss)))
    d.rounded_rectangle((rx1, cy, rx1 + card_w, cy + card_h), radius=int(18 * ss), fill=(36, 12, 18, 232), outline=(*WTB_RED, 225), width=max(2, int(3 * ss)))

    f_side = _load_font(int((36 if is_portrait else 38) * ss), bold=True)
    f_tag = _load_font(int(18 * ss), bold=True)
    d.text((lx1 + (card_w - d.textlength(left_lbl, font=f_side)) / 2, cy + card_h * 0.42), left_lbl, font=f_side, fill=(*WHITE, 255))
    d.text((rx1 + (card_w - d.textlength(right_lbl, font=f_side)) / 2, cy + card_h * 0.42), right_lbl, font=f_side, fill=(*WHITE, 255))
    d.text((lx1 + int(20 * ss), cy + int(18 * ss)), "CONTENDER 01", font=f_tag, fill=(*WTB_CYAN, 230))
    d.text((rx1 + int(20 * ss), cy + int(18 * ss)), "CONTENDER 02", font=f_tag, fill=(*WTB_RED, 230))

    # Glowing center VS badge
    vcx, vcy = rw / 2.0, cy + card_h / 2.0
    vr = int((34 + 3 * math.sin(t * 7.0)) * ss)
    d.ellipse((vcx - vr, vcy - vr, vcx + vr, vcy + vr), fill=(*WTB_RED, 250), outline=(*WHITE, 255), width=max(2, int(3 * ss)))
    f_vs = _load_font(int(28 * ss), bold=True)
    d.text((vcx - d.textlength("VS", font=f_vs) / 2, vcy - int(16 * ss)), "VS", font=f_vs, fill=(*WHITE, 255))

    bg.alpha_composite(layer)
    out = bg.convert("RGB")
    return out.resize((w, h), Image.Resampling.LANCZOS) if ss > 1.01 else out




# ---------------------------------------------------------------------------
# 6) TIMELINE_3D: Animated 3D Chronology & Breaking Milestone Axis
# ---------------------------------------------------------------------------
def render_3d_timeline_frame(
    w: int,
    h: int,
    t: float,
    dur: float = 3.5,
    headline: str = "TIMELINE",
    sentence: str = "",
    supersample: float = 1.0,
) -> Image.Image:
    """Renders an animated glowing 3D chronology beam with sliding milestone nodes & active year callout."""
    ss = max(1.0, min(2.0, float(supersample)))
    rw, rh = int(round(w * ss)), int(round(h * ss))
    is_portrait = rh > rw
    bg = _starfield_bg(rw, rh).convert("RGBA")
    layer = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    glow = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    d, gd = ImageDraw.Draw(layer), ImageDraw.Draw(glow)

    years = re.findall(r"\b(?:19|20)\d{2}\b", sentence or "")
    if len(years) >= 2:
        uniq_y = list(dict.fromkeys(years))[:3]
        nodes = uniq_y if len(uniq_y) == 3 else [uniq_y[0], "KEY SHIFT", uniq_y[-1]]
    elif years:
        y_end = int(years[-1])
        nodes = [str(y_end - 2), str(y_end - 1), str(y_end)]
    else:
        # Derive 3 real short milestones from the actual sentence instead of empty PHASE 01/02
        words_s = [re.sub(r"[^A-Za-z0-9$%'-]", "", w0) for w0 in (sentence or headline or "").split()]
        words_s = [w0 for w0 in words_s if len(w0) >= 3]
        if len(words_s) >= 6:
            def _clean_lbl(pair):
                s0 = " ".join(pair).upper()
                return s0 if len(s0) <= 20 else pair[0].upper()[:18]
            c1 = _clean_lbl(words_s[:2])
            c2 = _clean_lbl(words_s[len(words_s)//2 - 1 : len(words_s)//2 + 1])
            c3 = _clean_lbl(words_s[-2:])
            nodes = [c1, c2, c3]
        else:
            nodes = ["TRIGGER", "ESCALATION", "IMPACT"]

    prog = _ease_out_cubic(min(1.0, t / max(0.6, dur * 0.72)))
    y_axis = int(rh * (0.37 if is_portrait else 0.50))
    x1, x2 = int(rw * 0.12), int(rw * 0.88)

    # Base track + glowing progress beam
    d.line((x1, y_axis, x2, y_axis), fill=(90, 130, 175, 110), width=max(4, int(6 * ss)))
    cur_x = x1 + (x2 - x1) * prog
    gd.line((x1, y_axis, cur_x, y_axis), fill=(*WTB_RED, 180), width=max(10, int(14 * ss)))
    d.line((x1, y_axis, cur_x, y_axis), fill=(*WTB_RED, 255), width=max(4, int(6 * ss)))

    f_yr = _load_font(int((30 if is_portrait else 28) * ss), bold=True)
    pulse = 0.5 + 0.5 * math.sin(t * 7.5)
    for i, lbl in enumerate(nodes):
        frac = i / max(1, len(nodes) - 1)
        nx = x1 + (x2 - x1) * frac
        active = prog >= frac - 0.04
        col = WTB_RED if active else (130, 155, 185)
        r = int((14 if active else 10) * ss)
        if active and i == len(nodes) - 1:
            rr = int((20 + 14 * pulse) * ss)
            d.ellipse((nx - rr, y_axis - rr, nx + rr, y_axis + rr), outline=(*WTB_RED, 210), width=max(2, int(3 * ss)))
        d.ellipse((nx - r, y_axis - r, nx + r, y_axis + r), fill=(*col, 255), outline=(*WHITE, 255), width=max(2, int(2.5 * ss)))
        tw = d.textlength(lbl, font=f_yr)
        d.text((nx - tw / 2, y_axis - int(58 * ss)), lbl, font=f_yr, fill=(*WHITE, 255) if active else (160, 180, 205, 190))

    bg.alpha_composite(glow.filter(ImageFilter.GaussianBlur(radius=max(5, int(7 * ss)))))
    bg.alpha_composite(layer)
    out = bg.convert("RGB")
    return out.resize((w, h), Image.Resampling.LANCZOS) if ss > 1.01 else out


# ---------------------------------------------------------------------------
# 7) SPACE_SCIENCE_3D: Sunlit 3D Planetary / Scientific Telemetry Visualizer
# ---------------------------------------------------------------------------
def render_3d_space_science_frame(
    w: int,
    h: int,
    t: float,
    dur: float = 3.5,
    label: str = "SCIENCE & SPACE",
    supersample: float = 1.0,
) -> Image.Image:
    """Renders a glowing sunlit 3D planetary/molecular sphere with dual orbital telemetry rings & scan sweep."""
    ss = max(1.0, min(2.0, float(supersample)))
    rw, rh = int(round(w * ss)), int(round(h * ss))
    is_portrait = rh > rw
    bg = _starfield_bg(rw, rh).convert("RGBA")
    cx = rw * 0.5
    cy = rh * (0.37 if is_portrait else 0.49)
    rad = int(min(rw, rh) * (0.20 if is_portrait else 0.24))

    ocean_base, halo, sphere_mask = _phong_earth_base(rw, rh, int(round(cx)), int(round(cy)), rad)
    bg.alpha_composite(halo)
    orb = ocean_base.copy()
    orb.putalpha(sphere_mask)
    bg.alpha_composite(orb)

    layer = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    glow = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    d, gd = ImageDraw.Draw(layer), ImageDraw.Draw(glow)

    # Dual tilted 3D telemetry orbits + glowing orbiting satellite/probe dots
    for tilt, scale_r, col, spd in [(0.42, 1.55, WTB_CYAN, 1.1), (-0.58, 1.85, WTB_RED, -0.85)]:
        pts = []
        for k in range(61):
            ang = (k / 60.0) * math.tau
            rx, ry, rz = _rot3d(rad * scale_r * math.cos(ang), 0.0, rad * scale_r * math.sin(ang), tilt, t * 0.35, 0.15)
            pts.append((cx + rx, cy + ry * 0.72))
        gd.line(pts, fill=(*col, 130), width=max(5, int(7 * ss)))
        d.line(pts, fill=(*col, 225), width=max(2, int(3 * ss)))
        idx = int(((t * 18.0 * spd) % 60 + 60) % 60)
        sx, sy = pts[idx]
        sr = max(6, int(8 * ss))
        gd.ellipse((sx - sr * 2, sy - sr * 2, sx + sr * 2, sy + sr * 2), fill=(*col, 210))
        d.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=(*WHITE, 255))

    # Crisp scientific HUD bracket corners
    f_hud = _load_font(int(20 * ss), bold=True)
    d.text((int(rw * 0.08), int(cy - rad * 1.45)), f"TELEMETRY  //  {(label or 'SCIENCE').upper()[:24]}", font=f_hud, fill=(*WTB_CYAN, 230))
    bg.alpha_composite(glow.filter(ImageFilter.GaussianBlur(radius=max(4, int(7 * ss)))))
    bg.alpha_composite(layer)
    out = bg.convert("RGB")
    return out.resize((w, h), Image.Resampling.LANCZOS) if ss > 1.01 else out


# ---------------------------------------------------------------------------
# 8) ELECTION_POLL_3D: Animated 3D Split Power Meter & Demographic Bar Race
# ---------------------------------------------------------------------------
def render_3d_poll_meter_frame(
    w: int,
    h: int,
    t: float,
    dur: float = 3.5,
    headline: str = "PUBLIC DATA",
    sentence: str = "",
    supersample: float = 1.0,
) -> Image.Image:
    """Renders animated glowing cyan-vs-red split power bars climbing smoothly to the verified percentage."""
    ss = max(1.0, min(2.0, float(supersample)))
    rw, rh = int(round(w * ss)), int(round(h * ss))
    is_portrait = rh > rw
    bg = _starfield_bg(rw, rh).convert("RGBA")
    layer = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    m = re.search(r"(\d{1,2}(?:\.\d+)?)\s*%", sentence or "")
    if not m:
        # No verified percentage in narration: render a clean Evidence / Fact Brief instead of fake 58%/42% bars!
        return render_3d_evidence_board_frame(w, h, t, dur=dur, headline=headline, quote_text=sentence or headline, supersample=supersample)
    pct = max(5.0, min(95.0, float(m.group(1))))
    prog = _ease_out_cubic(min(1.0, t / max(0.6, dur * 0.65)))
    cur_pct = pct * prog
    rem_pct = (100.0 - pct) * prog

    pad = int(rw * 0.09)
    bw = rw - pad * 2
    bh = int((56 if is_portrait else 64) * ss)
    y0 = int(rh * (0.34 if is_portrait else 0.44))

    f_hdr = _load_font(int(24 * ss), bold=True)
    f_val = _load_font(int(36 * ss), bold=True)
    d.text((pad, y0 - int(48 * ss)), (headline or "PUBLIC DATA").upper()[:32], font=f_hdr, fill=(220, 232, 248, 240))

    # Bar 1 (Primary Red)
    d.rounded_rectangle((pad, y0, pad + bw, y0 + bh), radius=int(12 * ss), fill=(18, 26, 42, 220), outline=(255, 255, 255, 70), width=2)
    w1 = max(int(24 * ss), int(bw * (cur_pct / 100.0)))
    d.rounded_rectangle((pad, y0, pad + w1, y0 + bh), radius=int(12 * ss), fill=(*WTB_RED, 242))
    d.text((pad + int(18 * ss), y0 + int(8 * ss)), f"{cur_pct:.0f}%", font=f_val, fill=(*WHITE, 255))

    # Bar 2 (Contrast Cyan)
    y1 = y0 + bh + int(28 * ss)
    d.rounded_rectangle((pad, y1, pad + bw, y1 + bh), radius=int(12 * ss), fill=(18, 26, 42, 220), outline=(255, 255, 255, 70), width=2)
    w2 = max(int(24 * ss), int(bw * (rem_pct / 100.0)))
    d.rounded_rectangle((pad, y1, pad + w2, y1 + bh), radius=int(12 * ss), fill=(*WTB_CYAN, 235))
    d.text((pad + int(18 * ss), y1 + int(8 * ss)), f"{rem_pct:.0f}%", font=f_val, fill=(*WHITE, 255))

    bg.alpha_composite(layer)
    out = bg.convert("RGB")
    return out.resize((w, h), Image.Resampling.LANCZOS) if ss > 1.01 else out


# ---------------------------------------------------------------------------
# Overlay Components (Adaptive Cold Open, Frosted-Glass PiP, Spring Red Stat, Captions, CTA)
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# 9) CRISIS_WEATHER_3D: 3D Seismic/Thermal Radar Pulse & Severity Telemetry
# ---------------------------------------------------------------------------
def render_3d_crisis_radar_frame(
    w: int, h: int, t: float, dur: float = 3.5, label: str = "GLOBAL ALERT", supersample: float = 1.0
) -> Image.Image:
    ss = max(1.0, min(2.0, float(supersample)))
    rw, rh = int(round(w * ss)), int(round(h * ss))
    is_portrait = rh > rw
    bg = _starfield_bg(rw, rh).convert("RGBA")
    layer = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx, cy = rw // 2, int(rh * (0.44 if is_portrait else 0.50))
    max_r = int(min(rw, rh) * (0.40 if is_portrait else 0.36))
    # Tilted 3D radar rings (elliptical perspective)
    for idx in range(1, 6):
        rx = int(max_r * idx / 5.0)
        ry = int(rx * 0.52)
        d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), outline=(239, 68, 68, 65 + idx * 14), width=max(1, int(2 * ss)))
    # Expanding thermal shockwave
    wave = (t * 0.65) % 1.0
    wrx, wry = int(max_r * wave), int(max_r * wave * 0.52)
    wa = int(230 * (1.0 - wave))
    if wrx > 8:
        d.ellipse((cx - wrx, cy - wry, cx + wrx, cy + wry), outline=(251, 146, 60, wa), width=max(3, int(5 * ss)))
    # Sweeping radar beam
    ang = t * 2.2
    bx, by = cx + int(math.cos(ang) * max_r), cy + int(math.sin(ang) * max_r * 0.52)
    d.line((cx, cy, bx, by), fill=(248, 113, 113, 230), width=max(2, int(4 * ss)))
    d.ellipse((cx - int(10 * ss), cy - int(6 * ss), cx + int(10 * ss), cy + int(6 * ss)), fill=(*WTB_RED, 255))
    # Live seismic waveform along lower band
    wy0 = cy + int(max_r * 0.68)
    pts_w = []
    for k in range(44):
        px = int(rw * (0.14 + 0.72 * k / 43.0))
        amp = math.sin(k * 0.7 + t * 8.0) * math.exp(-((k - 22) ** 2) / 140.0) * (34 * ss)
        pts_w.append((px, wy0 + int(amp)))
    if len(pts_w) >= 2:
        d.line(pts_w, fill=(251, 146, 60, 235), width=max(2, int(3 * ss)))
    f_l = _load_font(int(22 * (min(rw, rh) / 1080.0)), bold=True)
    d.text((int(rw * 0.08), int(rh * (0.14 if is_portrait else 0.12))), f"● {label[:34]}", font=f_l, fill=(252, 165, 165, 240))
    bg.alpha_composite(layer)
    out = bg.convert("RGB")
    return out.resize((w, h), Image.Resampling.LANCZOS) if ss > 1.01 else out


# ---------------------------------------------------------------------------
# 10) HEALTH_BIO_3D: 3D Rotating Double-Helix / Bio-Telemetry Hologram
# ---------------------------------------------------------------------------
def render_3d_health_bio_frame(
    w: int, h: int, t: float, dur: float = 3.5, label: str = "HEALTH & BIO", supersample: float = 1.0
) -> Image.Image:
    ss = max(1.0, min(2.0, float(supersample)))
    rw, rh = int(round(w * ss)), int(round(h * ss))
    is_portrait = rh > rw
    bg = _starfield_bg(rw, rh).convert("RGBA")
    layer = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx, cy = rw // 2, int(rh * (0.45 if is_portrait else 0.50))
    span_x = int(rw * (0.36 if is_portrait else 0.34))
    amp_y = int(rh * (0.11 if is_portrait else 0.17))
    n_pts = 28
    strand_a, strand_b = [], []
    for i in range(n_pts):
        u = i / float(n_pts - 1)
        px = int(cx - span_x + 2 * span_x * u)
        phase = u * 4.0 * math.pi + t * 2.4
        ya = int(cy + math.sin(phase) * amp_y)
        yb = int(cy - math.sin(phase) * amp_y)
        za = math.cos(phase)
        strand_a.append((px, ya, za))
        strand_b.append((px, yb, -za))
        # Base-pair rung
        if i % 2 == 0:
            d.line((px, ya, px, yb), fill=(148, 240, 220, 120), width=max(1, int(2 * ss)))
    d.line([(p0[0], p0[1]) for p0 in strand_a], fill=(34, 211, 238, 235), width=max(3, int(5 * ss)))
    d.line([(p0[0], p0[1]) for p0 in strand_b], fill=(52, 211, 153, 235), width=max(3, int(5 * ss)))
    for px, py, pz in strand_a + strand_b:
        r_n = max(4, int((7 + 3 * pz) * ss))
        col = (34, 211, 238, 255) if pz >= 0 else (16, 185, 129, 210)
        d.ellipse((px - r_n, py - r_n, px + r_n, py + r_n), fill=col, outline=(*WHITE, 200), width=max(1, int(ss)))
    f_l = _load_font(int(22 * (min(rw, rh) / 1080.0)), bold=True)
    d.text((int(rw * 0.08), int(rh * (0.14 if is_portrait else 0.12))), f"● {label[:34]}", font=f_l, fill=(110, 231, 183, 245))
    bg.alpha_composite(layer)
    out = bg.convert("RGB")
    return out.resize((w, h), Image.Resampling.LANCZOS) if ss > 1.01 else out


# ---------------------------------------------------------------------------
# 11) NETWORK_FLOW_3D: 3D Interconnected Global Power / Supply-Chain Node Web
# ---------------------------------------------------------------------------
def render_3d_network_flow_frame(
    w: int, h: int, t: float, dur: float = 3.5, headline: str = "GLOBAL NETWORK", sentence: str = "", supersample: float = 1.0
) -> Image.Image:
    ss = max(1.0, min(2.0, float(supersample)))
    rw, rh = int(round(w * ss)), int(round(h * ss))
    is_portrait = rh > rw
    bg = _starfield_bg(rw, rh).convert("RGBA")
    layer = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx, cy = rw // 2, int(rh * (0.45 if is_portrait else 0.50))
    rx_o, ry_o = int(rw * (0.34 if is_portrait else 0.32)), int(rh * (0.18 if is_portrait else 0.25))
    # Extract up to 5 real capitalized entity/keyword nodes from the spoken sentence
    _net_stop = {"the", "this", "that", "with", "from", "they", "when", "what", "here", "there", "where", "fox", "news", "cnn", "bbc", "says", "said", "also", "into", "over", "after", "before", "under", "about", "their", "would", "could", "should", "while", "being", "which", "these", "those", "still", "more", "some", "many"}
    cand_nodes = [w0.upper() for w0 in re.findall(r"\b[A-Z][a-zA-Z]{3,}\b", sentence or "") if w0.lower() not in _net_stop]
    seen_n = []
    for cn in cand_nodes:
        if cn not in seen_n:
            seen_n.append(cn)
    nodes = (seen_n + ["SUPPLY", "MARKETS", "POLICY", "IMPACT", "GLOBAL"])[:5]
    # Center hub + 5 orbiting 3D nodes
    pts = []
    for i, n_lbl in enumerate(nodes):
        ang = t * 0.45 + i * (2.0 * math.pi / len(nodes))
        nx = cx + int(math.cos(ang) * rx_o)
        ny = cy + int(math.sin(ang) * ry_o)
        pts.append((nx, ny, n_lbl))
        d.line((cx, cy, nx, ny), fill=(56, 189, 248, 130), width=max(2, int(3 * ss)))
        # Animated glowing data packet travelling along each spoke
        pkt = (t * 0.85 + i * 0.19) % 1.0
        px = int(cx + (nx - cx) * pkt)
        py = int(cy + (ny - cy) * pkt)
        pr = max(4, int(6 * ss))
        d.ellipse((px - pr, py - pr, px + pr, py + pr), fill=(250, 204, 21, 255))
    for i in range(len(pts)):
        x1, y1, _ = pts[i]
        x2, y2, _ = pts[(i + 1) % len(pts)]
        d.line((x1, y1, x2, y2), fill=(239, 68, 68, 95), width=max(1, int(2 * ss)))
    f_n = _load_font(int((20 if is_portrait else 18) * (min(rw, rh) / 1080.0)), bold=True)
    # Hub
    hr = int(26 * ss)
    d.ellipse((cx - hr, cy - hr, cx + hr, cy + hr), fill=(*WTB_RED, 245), outline=(*WHITE, 255), width=max(2, int(3 * ss)))
    for nx, ny, n_lbl in pts:
        nr = int(16 * ss)
        d.ellipse((nx - nr, ny - nr, nx + nr, ny + nr), fill=(15, 28, 48, 245), outline=(56, 189, 248, 255), width=max(2, int(3 * ss)))
        tw = d.textlength(n_lbl[:12], font=f_n)
        d.text((nx - tw / 2, ny + nr + int(6 * ss)), n_lbl[:12], font=f_n, fill=(*WHITE, 250))
    f_l = _load_font(int(22 * (min(rw, rh) / 1080.0)), bold=True)
    d.text((int(rw * 0.08), int(rh * (0.14 if is_portrait else 0.12))), f"● {headline[:34]}", font=f_l, fill=(125, 211, 252, 245))
    bg.alpha_composite(layer)
    out = bg.convert("RGB")
    return out.resize((w, h), Image.Resampling.LANCZOS) if ss > 1.01 else out


def draw_24h_cold_open_overlay(im: Image.Image, t: float, dur: float = 3.0) -> Image.Image:
    """Signature 'THIS IS WHAT HAPPENED IN THE LAST 24 HOURS' + glowing red digital countdown timer."""
    w, h = im.size
    s = min(w, h) / 1080.0
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for y in range(int(h * 0.42)):
        d.line((0, y, w, y), fill=(3, 7, 15, int(175 * (1.0 - y / (h * 0.42)) ** 1.35)))

    f_big = _load_font(int((66 if h > w else 58) * s), bold=True)
    y_top = int(h * (0.14 if h > w else 0.13))
    line1 = "THIS IS WHAT HAPPENED"
    x1 = (w - d.textlength(line1, font=f_big)) / 2.0
    for ox, oy in [(-3, -3), (3, -3), (-3, 3), (3, 3)]:
        d.text((x1 + ox, y_top + oy), line1, font=f_big, fill=(0, 0, 0, 235))
    d.text((x1, y_top), line1, font=f_big, fill=(*WHITE, 255))

    p_pre, p_red = "IN THE LAST ", "24 HOURS"
    w_pre, w_red = d.textlength(p_pre, font=f_big), d.textlength(p_red, font=f_big)
    x2, y2 = (w - (w_pre + w_red)) / 2.0, y_top + int(78 * s)
    for ox, oy in [(-3, -3), (3, -3), (-3, 3), (3, 3)]:
        d.text((x2 + ox, y2 + oy), p_pre, font=f_big, fill=(0, 0, 0, 235))
        d.text((x2 + w_pre + ox, y2 + oy), p_red, font=f_big, fill=(0, 0, 0, 235))
    d.text((x2, y2), p_pre, font=f_big, fill=(*WHITE, 255))
    d.text((x2 + w_pre, y2), p_red, font=f_big, fill=(*WTB_RED, 255))

    prog = max(0.0, min(1.0, t / max(0.5, dur)))
    mins_left = max(0, int((1.0 - prog) * 24 * 60))
    timer_txt = f"{mins_left // 60:02d}:{mins_left % 60:02d}"
    f_tm = _load_font(int((54 if h > w else 44) * s), bold=True)
    tw_t = d.textlength(timer_txt, font=f_tm)
    bw, bh = int(tw_t + 58 * s), int(84 * s)
    bx, by = int((w - bw) / 2.0), y2 + int(102 * s)

    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(glow).rounded_rectangle((bx - 6, by - 6, bx + bw + 6, by + bh + 6), radius=int(16 * s), outline=(*WTB_RED, 195), width=8)
    layer.alpha_composite(glow.filter(ImageFilter.GaussianBlur(radius=7)))
    d.rounded_rectangle((bx, by, bx + bw, by + bh), radius=int(14 * s), fill=(18, 8, 12, 228), outline=(*WTB_RED, 248), width=3)
    d.text((bx + (bw - tw_t) / 2.0, by + int(12 * s)), timer_txt, font=f_tm, fill=(*WTB_RED, 255))

    f_br = _load_font(int(24 * s), bold=True)
    br_txt = "WORLD TALK BRIEF"
    d.text(((w - d.textlength(br_txt, font=f_br)) / 2.0, int(h * 0.90)), br_txt, font=f_br, fill=(255, 255, 255, 220))
    return Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB")


def draw_dynamic_cold_open_overlay(im: Image.Image, headline: str, t: float, dur: float = 3.0, is_24h_roundup: bool = False) -> Image.Image:
    """Uses 24h timer for global news roundups; otherwise renders a punchy topic-specific red-highlight hook."""
    if is_24h_roundup:
        return draw_24h_cold_open_overlay(im, t, dur=dur)
    w, h = im.size
    s = min(w, h) / 1080.0
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for y in range(int(h * 0.36)):
        d.line((0, y, w, y), fill=(3, 7, 15, int(185 * (1.0 - y / (h * 0.36)) ** 1.3)))

    words = [wd for wd in (headline or "WORLD TALK BRIEF").upper().split() if wd][:8]
    f_big = _load_font(int((62 if h > w else 54) * s), bold=True)
    space_w = d.textlength(" ", font=f_big)
    max_w = w * 0.88
    lines, cur, cw = [], [], 0.0
    for idx, wd in enumerate(words):
        ww = d.textlength(wd, font=f_big)
        if cur and cw + space_w + ww > max_w:
            lines.append(cur)
            cur, cw = [(idx, wd, ww)], ww
        else:
            cur.append((idx, wd, ww))
            cw += (space_w if len(cur) > 1 else 0.0) + ww
    if cur:
        lines.append(cur)

    y = int(h * (0.11 if h > w else 0.12))
    # Highlight numbers or the final punch words in bright red
    red_indices = {idx for idx, wd, _ in [item for ln in lines for item in ln] if any(ch.isdigit() for ch in wd)}
    if not red_indices and words:
        red_indices = {len(words) - 1, max(0, len(words) - 2)}

    for ln in lines[:2]:
        lw = sum(item[2] for item in ln) + space_w * max(0, len(ln) - 1)
        x = (w - lw) / 2.0
        for idx, wd, ww in ln:
            col = WTB_RED if idx in red_indices else WHITE
            for ox, oy in [(-4, -4), (4, -4), (-4, 4), (4, 4), (0, 6)]:
                d.text((x + ox, y + oy), wd, font=f_big, fill=(0, 0, 0, 238))
            d.text((x, y), wd, font=f_big, fill=(*col, 255))
            x += ww + space_w
        y += int(76 * s)

    # Clean World Talk Brief top-live pill
    f_br = _load_font(int(22 * s), bold=True)
    br = "WORLD TALK BRIEF"
    bw = d.textlength(br, font=f_br) + int(42 * s)
    bx = (w - bw) / 2.0
    by = int(h * 0.052)
    d.rounded_rectangle((bx, by, bx + bw, by + int(36 * s)), radius=int(18 * s), fill=(12, 16, 28, 210), outline=(*WTB_RED, 210), width=2)
    d.ellipse((bx + int(14 * s), by + int(12 * s), bx + int(26 * s), by + int(24 * s)), fill=(*WTB_RED, 255))
    d.text((bx + int(34 * s), by + int(6 * s)), br, font=f_br, fill=(*WHITE, 245))
    return Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB")


def draw_glass_pip_card(im: Image.Image, evidence_im: Image.Image, label: str = "WORLD TALK BRIEF", t: float = 0.0) -> Image.Image:
    w, h = im.size
    is_portrait = h > w
    s = min(w, h) / 1080.0
    card_w = int(w * (0.86 if is_portrait else 0.28))
    card_h = int(card_w * (0.56 if is_portrait else 0.58))
    header_h = int(42 * s)
    total_h = header_h + card_h

    enter = _ease_out_cubic(t / 0.38) if t < 0.38 else 1.0
    slide_dy = int((1.0 - enter) * 44 * s)
    cx = (w - card_w) // 2 if is_portrait else (w - card_w - int(w * 0.038))
    cy = (int(h * 0.56) if is_portrait else h - total_h - int(h * 0.165)) + slide_dy

    base_rgba = im.convert("RGBA")
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((cx + 4, cy + 12, cx + card_w + 4, cy + total_h + 12), radius=int(20 * s), fill=(0, 0, 0, 185))
    layer.alpha_composite(sh.filter(ImageFilter.GaussianBlur(radius=16)))

    crop_box = (max(0, cx), max(0, cy), min(w, cx + card_w), min(h, cy + total_h))
    if crop_box[2] > crop_box[0] + 8 and crop_box[3] > crop_box[1] + 8:
        bg_slice = im.crop(crop_box).filter(ImageFilter.GaussianBlur(radius=14)).convert("RGBA")
        frosted = Image.alpha_composite(bg_slice, Image.new("RGBA", bg_slice.size, (10, 14, 24, 178)))
        cmask = Image.new("L", bg_slice.size, 0)
        ImageDraw.Draw(cmask).rounded_rectangle((0, 0, bg_slice.width, bg_slice.height), radius=int(18 * s), fill=255)
        frosted.putalpha(cmask)
        layer.alpha_composite(frosted, (crop_box[0], crop_box[1]))

    d = ImageDraw.Draw(layer)
    d.rounded_rectangle((cx, cy, cx + card_w, cy + total_h), radius=int(18 * s), outline=(255, 255, 255, 130), width=2)

    inner_w, inner_h = card_w - 10, card_h - 8
    ev_pil = evidence_im if isinstance(evidence_im, Image.Image) else Image.fromarray(np.asarray(evidence_im, dtype=np.uint8))
    fitted = ImageOps.fit(ev_pil.convert("RGB"), (inner_w, inner_h), method=Image.Resampling.LANCZOS, centering=(0.5, 0.32))
    mask = Image.new("L", (inner_w, inner_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, inner_w, inner_h), radius=int(12 * s), fill=255)
    f_rgba = fitted.convert("RGBA")
    f_rgba.putalpha(mask)
    layer.alpha_composite(f_rgba, (cx + 5, cy + header_h + 2))

    clean_lbl = re.sub(r"\b(BBC|REUTERS|RT|CBS|NBC|AL JAZEERA|FRANCE 24|DESANTA|CNN|FOX)\b", "", (label or "").upper()).strip() or "WORLD TALK BRIEF"
    dot_a = int(165 + 90 * (0.5 + 0.5 * math.sin(t * 7.0)))
    dx, dy, r_dot = cx + int(22 * s), cy + header_h // 2, max(5, int(7 * s))
    d.ellipse((dx - r_dot, dy - r_dot, dx + r_dot, dy + r_dot), fill=(*WTB_RED, dot_a))
    d.text((dx + int(16 * s), cy + int(11 * s)), clean_lbl[:30], font=_load_font(int(21 * s), bold=True), fill=(*WHITE, 248))
    # Subtle live broadcast audio equalizer bars on right side of PiP header
    eq_x = cx + card_w - int(58 * s)
    eq_mid = cy + header_h // 2
    for bi in range(5):
        bh = max(4, int((5 + 9 * abs(math.sin(t * 11.0 + bi * 1.15))) * s))
        bx = eq_x + int(bi * 9 * s)
        d.rounded_rectangle((bx, eq_mid - bh, bx + max(3, int(4 * s)), eq_mid + bh), radius=2, fill=(*WTB_RED, 235) if bi % 2 == 0 else (*WHITE, 210))

    if enter < 0.99:
        layer.putalpha(layer.split()[-1].point(lambda v: int(v * enter)))
    return Image.alpha_composite(base_rgba, layer).convert("RGB")


def draw_red_impact_stat(im: Image.Image, number_str: str, subtitle: str = "", kicker: str = "", has_pip: bool = False, t_since_appear: float = 1.0) -> Image.Image:
    if isinstance(number_str, dict):
        if not subtitle:
            subtitle = str(number_str.get("label") or "")
        number_str = str(number_str.get("display") or number_str.get("raw") or "")
    if not number_str or str(number_str).strip().startswith("{"):
        return im
    w, h = im.size
    is_portrait = h > w
    s = min(w, h) / 1080.0
    pop = _ease_out_back(min(1.0, t_since_appear / 0.36))
    eff_s = s * (0.72 + 0.28 * pop)

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f_num = _load_font(int((126 if is_portrait else 112) * eff_s), bold=True)
    f_sub = _load_font(int((30 if is_portrait else 26) * s), bold=True)
    f_kick = _load_font(int((24 if is_portrait else 20) * s), bold=True)

    num_txt = str(number_str).strip()
    nw = d.textlength(num_txt, font=f_num)
    sub_txt = subtitle.strip()[:36] if subtitle else ""
    sub_w = d.textlength(sub_txt, font=f_sub) if sub_txt else 0
    cx = w / 2.0 if is_portrait else w * 0.72
    base_y = int(h * (0.37 if has_pip else 0.54)) if is_portrait else int(h * 0.50)

    pad_x, pad_y = int(42 * s), int(26 * s)
    box_w = int(max(nw, sub_w, 290 * s) + pad_x * 2)
    bx1 = int(cx - box_w / 2)
    by1 = base_y - int(46 * s) if kicker else base_y - pad_y
    by2 = base_y + int(166 * s) if sub_txt else base_y + int(128 * s)
    d.rounded_rectangle((bx1, by1, bx1 + box_w, by2), radius=int(20 * s), fill=(6, 10, 20, 185), outline=(*WTB_RED, 180), width=2)

    if kicker:
        kw = d.textlength(kicker.upper(), font=f_kick)
        d.text((cx - kw / 2, base_y - int(32 * s)), kicker.upper(), font=f_kick, fill=(235, 240, 248, 240))
    nx = cx - nw / 2.0
    for ox, oy in [(-4, 4), (4, 4), (0, 6)]:
        d.text((nx + ox, base_y + oy), num_txt, font=f_num, fill=(0, 0, 0, 220))
    d.text((nx, base_y), num_txt, font=f_num, fill=(*WTB_RED, 255))
    if sub_txt:
        d.text((cx - sub_w / 2, base_y + int(124 * s)), sub_txt, font=f_sub, fill=(*WHITE, 248))
    return Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB")


def draw_globe_cta_overlay(im: Image.Image, t: float, dur: float = 4.0) -> Image.Image:
    w, h = im.size
    s = min(w, h) / 1080.0
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    pulse = 1.0 + 0.04 * math.sin(t * 7.5)
    f_btn = _load_font(int(44 * s * pulse), bold=True)
    txt = "+ SUBSCRIBE"
    tw = d.textlength(txt, font=f_btn)
    bw, bh = int(tw + 76 * s), int(86 * s)
    is_portrait = h > w
    # Portrait 9:16: sit cleanly at 58% height so the button + handle end above 67%, leaving >140px clear gap above 79% subtitles!
    bx, by = int((w - bw) / 2.0), int(h * (0.58 if is_portrait else 0.72))

    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(glow).rounded_rectangle((bx - 8, by - 8, bx + bw + 8, by + bh + 8), radius=int(24 * s), fill=(*WTB_RED, 165))
    layer.alpha_composite(glow.filter(ImageFilter.GaussianBlur(radius=14)))
    d.rounded_rectangle((bx, by, bx + bw, by + bh), radius=int(20 * s), fill=(*WTB_RED, 250), outline=(*WHITE, 220), width=3)
    d.text((bx + (bw - tw) / 2.0, by + int(16 * s)), txt, font=f_btn, fill=(*WHITE, 255))

    f_sub = _load_font(int(26 * s), bold=True)
    sub = "WORLD TALK BRIEF  •  @WORLDTALKBRIEF"
    d.text(((w - d.textlength(sub, font=f_sub)) / 2.0, by + bh + int(22 * s)), sub, font=f_sub, fill=(240, 246, 255, 235))
    return Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB")


def draw_kinetic_top_captions(im: Image.Image, cues: list, t: float, accent_color: tuple = WTB_RED) -> Image.Image:
    cue = next((c for c in cues if c["start"] <= t <= c["end"] + 0.06), None)
    if not cue:
        return im
    w, h = im.size
    s = w / 1080.0
    words = str(cue.get("text") or "").upper().split()
    if not words:
        return im

    timed = cue.get("words") or []
    if timed and len(timed) == len(words):
        active_idx = 0
        for i_w, tw in enumerate(timed):
            if float(tw.get("start", 0.0)) <= t:
                active_idx = i_w
    else:
        dur = max(0.15, float(cue["end"]) - float(cue["start"]))
        active_idx = min(len(words) - 1, int(max(0.0, min(0.999, (t - float(cue["start"])) / dur)) * len(words)))

    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = _load_font(int(58 * s), bold=True)
    space_w = d.textlength(" ", font=f)
    max_w = w * 0.88

    lines, cur, cur_w = [], [], 0.0
    for idx, wd in enumerate(words):
        ww = d.textlength(wd, font=f)
        if cur and cur_w + space_w + ww > max_w:
            lines.append(cur)
            cur, cur_w = [(idx, wd, ww)], ww
        else:
            cur.append((idx, wd, ww))
            cur_w += (space_w if len(cur) > 1 else 0.0) + ww
    if cur:
        lines.append(cur)

    line_h = int(74 * s)
    y = int(h * 0.095)
    for line in lines:
        lw = sum(item[2] for item in line) + space_w * max(0, len(line) - 1)
        x = (w - lw) / 2.0
        for idx, wd, ww in line:
            is_hi = (idx == active_idx or any(ch.isdigit() for ch in wd))
            col = accent_color if is_hi else WHITE
            if idx == active_idx:
                pad_x, pad_y = int(12 * s), int(4 * s)
                d.rounded_rectangle((x - pad_x, y - pad_y, x + ww + pad_x, y + int(62 * s) + pad_y), radius=int(12 * s), fill=(220, 38, 38, 62))
            for ox, oy in [(-4, -4), (4, -4), (-4, 4), (4, 4), (0, 6)]:
                d.text((x + ox, y + oy), wd, font=f, fill=(0, 0, 0, 242))
            d.text((x, y), wd, font=f, fill=(*col, 255))
            x += ww + space_w
        y += line_h
    return Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB")


def draw_editorial_info_overlay(
    im: Image.Image,
    headline: str = "",
    summary: str = "",
    kicker: str = "KEY BRIEF",
    t: float = 1.0,
) -> Image.Image:
    """V136 Broadcast Information Overlay: ensures every 3D map or infographic displays crisp, readable context (never empty space)."""
    hl = re.sub(r"\s+", " ", str(headline or "")).strip().upper()[:44]
    sm = re.sub(r"\s+", " ", str(summary or "")).strip()
    if not hl and not sm:
        return im
    w, h = im.size
    is_portrait = h > w
    s = min(w, h) / 1080.0
    slide = _ease_out_cubic(min(1.0, max(0.0, t / 0.35)))
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    f_kick = _load_font(int((18 if is_portrait else 17) * s), bold=True)
    f_hl = _load_font(int((30 if is_portrait else 32) * s), bold=True)
    f_sm = _load_font(int((22 if is_portrait else 22) * s), bold=False)

    box_w = int(w * (0.86 if is_portrait else 0.44))
    pad_x = int(20 * s)
    pad_y = int(14 * s)
    inner_w = box_w - pad_x * 2

    # Wrap summary to max 2 crisp lines
    sm_lines = []
    if sm:
        cur = ""
        for word in sm.split():
            cand = (cur + " " + word).strip()
            if d.textlength(cand, font=f_sm) <= inner_w:
                cur = cand
            else:
                if cur:
                    sm_lines.append(cur)
                cur = word
                if len(sm_lines) >= 2:
                    break
        if cur and len(sm_lines) < 2:
            sm_lines.append(cur)
        if len(sm_lines) == 2 and len(sm.split()) > len(" ".join(sm_lines).split()):
            sm_lines[1] = sm_lines[1][: max(10, len(sm_lines[1]) - 3)].rstrip(".,;:") + "..."

    kick_h = int(24 * s) if kicker else 0
    hl_h = int(38 * s) if hl else 0
    sm_h = len(sm_lines) * int(29 * s) + (int(6 * s) if sm_lines else 0)
    box_h = pad_y * 2 + kick_h + hl_h + sm_h

    if is_portrait:
        bx0 = (w - box_w) // 2
        by0 = int(h * 0.145) - int((1.0 - slide) * 24 * s)
    else:
        bx0 = int(w * 0.042) - int((1.0 - slide) * 32 * s)
        by0 = int(h * 0.068)

    d.rounded_rectangle(
        (bx0, by0, bx0 + box_w, by0 + box_h),
        radius=int(12 * s),
        fill=(9, 15, 28, 208),
        outline=(255, 255, 255, 42),
        width=max(1, int(1.5 * s)),
    )
    # Crisp red broadcast accent stripe on left edge
    d.rounded_rectangle(
        (bx0, by0, bx0 + int(6 * s), by0 + box_h),
        radius=int(3 * s),
        fill=(*WTB_RED, 255),
    )

    cy = by0 + pad_y
    if kicker:
        d.text((bx0 + pad_x, cy), str(kicker).upper()[:28], font=f_kick, fill=(250, 204, 21, 245))
        cy += kick_h
    if hl:
        d.text((bx0 + pad_x, cy), hl, font=f_hl, fill=(255, 255, 255, 255))
        cy += hl_h
    if sm_lines:
        cy += int(4 * s)
        for ln in sm_lines:
            d.text((bx0 + pad_x, cy), ln, font=f_sm, fill=(215, 226, 242, 240))
            cy += int(29 * s)

    return Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB")


# ==============================================================================
# V137 BROADCAST DOCUMENTARY STUDIO REDESIGN (Vox / Netflix / Think School Craft)
# Zero empty starfields, zero 60%-empty boxes, real structured information cards!
# ==============================================================================

def _editorial_studio_bg(rw: int, rh: int, accent=(220, 38, 38), backdrop_im=None) -> Image.Image:
    """Rich broadcast-studio dark gradient backdrop with subtle architectural grid and optional dimmed real photo texture."""
    y = np.linspace(0.0, 1.0, rh, dtype=np.float32)[:, None]
    x = np.linspace(0.0, 1.0, rw, dtype=np.float32)[None, :]
    rad = np.sqrt((x - 0.5) ** 2 + (y - 0.38) ** 2)
    glow = np.clip(1.0 - rad * 1.15, 0.0, 1.0)
    r = np.clip(10 + 18 * glow + (accent[0] * 0.06) * np.clip(1.0 - y * 1.6, 0.0, 1.0), 0, 255).astype(np.uint8)
    g = np.clip(16 + 24 * glow + (accent[1] * 0.04) * np.clip(1.0 - y * 1.6, 0.0, 1.0), 0, 255).astype(np.uint8)
    b = np.clip(28 + 38 * glow + (accent[2] * 0.05) * np.clip(1.0 - y * 1.6, 0.0, 1.0), 0, 255).astype(np.uint8)
    base = Image.fromarray(np.stack([r, g, b], axis=-1), mode="RGB").convert("RGBA")

    if backdrop_im is not None:
        try:
            ph = backdrop_im if isinstance(backdrop_im, Image.Image) else Image.fromarray(np.asarray(backdrop_im, dtype=np.uint8))
            ph = ImageOps.fit(ph.convert("RGB"), (rw, rh), method=Image.Resampling.BILINEAR)
            ph = ph.filter(ImageFilter.GaussianBlur(radius=max(8, int(min(rw, rh) * 0.014)))).convert("RGBA")
            ph.putalpha(58)
            base = Image.alpha_composite(base, ph)
        except Exception:
            pass

    grid = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    step = max(56, int(min(rw, rh) * 0.075))
    for gy in range(0, rh, step):
        gd.line((0, gy, rw, gy), fill=(255, 255, 255, 11), width=1)
    for gx in range(0, rw, step):
        gd.line((gx, 0, gx, rh), fill=(255, 255, 255, 11), width=1)
    return Image.alpha_composite(base, grid)


def _wrap_lines_px(draw, text: str, fnt, max_w: int, max_lines: int = 4):
    words = re.sub(r"\s+", " ", str(text or "")).strip().split()
    if not words:
        return []
    lines, cur = [], ""
    for w0 in words:
        cand = (cur + " " + w0).strip()
        if draw.textlength(cand, font=fnt) <= max_w:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = w0
            if len(lines) >= max_lines:
                break
    if cur and len(lines) < max_lines:
        lines.append(cur)
    return lines[:max_lines]


def render_3d_evidence_board_frame(
    w: int,
    h: int,
    t: float,
    dur: float = 3.5,
    headline: str = "KEY RECORD",
    quote_text: str = "",
    supersample: float = 1.0,
    backdrop_im=None,
) -> Image.Image:
    """V137 Broadcast Documentary Dossier Card: centered, auto-sized, zero empty dead space, animated amber/red highlighter."""
    ss = max(1.0, min(2.0, float(supersample)))
    rw, rh = int(round(w * ss)), int(round(h * ss))
    is_portrait = rh > rw
    s = min(rw, rh) / 1080.0
    bg = _editorial_studio_bg(rw, rh, accent=WTB_RED, backdrop_im=backdrop_im)
    layer = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    enter = _ease_out_cubic(min(1.0, t / 0.35))
    cw = int(rw * (0.88 if is_portrait else 0.76))
    pad_x = int(42 * s)
    pad_y = int(32 * s)
    inner_w = cw - pad_x * 2

    f_kick = _load_font(int((20 if is_portrait else 22) * s), bold=True)
    f_hl = _load_font(int((42 if is_portrait else 48) * s), bold=True)
    f_body = _load_font(int((30 if is_portrait else 34) * s), bold=False)
    f_foot = _load_font(int((18 if is_portrait else 19) * s), bold=True)

    hl_txt = re.sub(r"\s+", " ", str(headline or "KEY BRIEFING")).strip().upper()[:48]
    body_txt = re.sub(r"\s+", " ", str(quote_text or headline or "")).strip()
    hl_lines = _wrap_lines_px(d, hl_txt, f_hl, inner_w, max_lines=2)
    body_lines = _wrap_lines_px(d, body_txt, f_body, inner_w, max_lines=4)

    hl_lh = int((50 if is_portrait else 58) * s)
    bd_lh = int((42 if is_portrait else 48) * s)
    ch = pad_y * 2 + int(42 * s) + len(hl_lines) * hl_lh + int(22 * s) + len(body_lines) * bd_lh + int(46 * s)
    ch = min(int(rh * 0.68), max(int(rh * 0.30), ch))

    cx = (rw - cw) // 2
    cy = int((rh - ch) * (0.44 if is_portrait else 0.45)) + int((1.0 - enter) * 28 * s)

    # Soft studio drop shadow
    sh = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((cx + 8, cy + 16, cx + cw + 8, cy + ch + 16), radius=int(20 * s), fill=(0, 0, 0, 195))
    layer.alpha_composite(sh.filter(ImageFilter.GaussianBlur(radius=int(18 * s))))

    # Main frosted dossier card
    d.rounded_rectangle((cx, cy, cx + cw, cy + ch), radius=int(18 * s), fill=(11, 18, 32, 238), outline=(255, 255, 255, 48), width=max(2, int(2 * s)))
    # Top crimson accent bar
    d.rounded_rectangle((cx, cy, cx + cw, cy + int(7 * s)), radius=int(3 * s), fill=(*WTB_RED, 255))

    y_cur = cy + pad_y
    # Kicker with live red dot
    pulse_a = int(170 + 85 * (0.5 + 0.5 * math.sin(t * 6.5)))
    d.ellipse((cx + pad_x, y_cur + int(5 * s), cx + pad_x + int(14 * s), y_cur + int(19 * s)), fill=(*WTB_RED, pulse_a))
    d.text((cx + pad_x + int(24 * s), y_cur), "WORLD TALK BRIEF  •  DOCUMENTARY DOSSIER", font=f_kick, fill=(250, 204, 21, 245))
    y_cur += int(42 * s)

    for ln in hl_lines:
        d.text((cx + pad_x, y_cur), ln, font=f_hl, fill=(255, 255, 255, 255))
        y_cur += hl_lh

    d.line((cx + pad_x, y_cur + int(4 * s), cx + cw - pad_x, y_cur + int(4 * s)), fill=(255, 255, 255, 36), width=max(1, int(1.5 * s)))
    y_cur += int(22 * s)

    # Animated highlighter sweep across first 2 body lines
    sweep = _ease_out_cubic(min(1.0, max(0.0, (t - 0.25) / max(0.6, dur * 0.55))))
    for idx_l, ln in enumerate(body_lines):
        lw = d.textlength(ln, font=f_body)
        if idx_l < 2 and sweep > 0.02:
            line_prog = min(1.0, max(0.0, sweep * 2.0 - idx_l * 0.75))
            if line_prog > 0.01:
                hw = int(lw * line_prog)
                d.rounded_rectangle(
                    (cx + pad_x - int(6 * s), y_cur - int(2 * s), cx + pad_x + hw + int(8 * s), y_cur + int(40 * s)),
                    radius=int(6 * s),
                    fill=(234, 88, 12, 165),
                )
        d.text((cx + pad_x, y_cur), ln, font=f_body, fill=(244, 247, 252, 255))
        y_cur += bd_lh

    # Clean bottom strip
    d.text((cx + pad_x, cy + ch - int(36 * s)), "VERIFIED GLOBAL BRIEFING", font=f_foot, fill=(148, 163, 184, 210))

    out = Image.alpha_composite(bg, layer).convert("RGB")
    return out.resize((w, h), Image.Resampling.LANCZOS) if ss > 1.0 else out


def render_3d_timeline_frame(
    w: int,
    h: int,
    t: float,
    dur: float = 3.5,
    headline: str = "TIMELINE",
    sentence: str = "",
    supersample: float = 1.0,
    backdrop_im=None,
) -> Image.Image:
    """V137 Broadcast 3-Card Chronology: replaces empty horizontal line with 3 real structured milestone cards."""
    ss = max(1.0, min(2.0, float(supersample)))
    rw, rh = int(round(w * ss)), int(round(h * ss))
    is_portrait = rh > rw
    s = min(rw, rh) / 1080.0
    bg = _editorial_studio_bg(rw, rh, accent=(56, 189, 248), backdrop_im=backdrop_im)
    layer = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    # Extract 3 meaningful clauses from the sentence
    clean_s = re.sub(r"\s+", " ", str(sentence or headline or "")).strip()
    years = list(dict.fromkeys(re.findall(r"\b(?:19|20)\d{2}\b", clean_s)))
    parts = [p.strip(" ,;:-") for p in re.split(r"[,;]|\b(?:before|after|then|while|until|as|and)\b", clean_s, flags=re.I) if len(p.strip().split()) >= 2]
    if len(parts) < 3:
        words = clean_s.split()
        chunk = max(2, len(words) // 3)
        parts = [
            " ".join(words[:chunk]) or "Initial trigger event",
            " ".join(words[chunk : chunk * 2]) or "Key escalation point",
            " ".join(words[chunk * 2 :]) or "Current global impact",
        ]
    parts = parts[:3]
    badges = [years[i] if i < len(years) else f"STEP 0{i+1}" for i in range(3)]

    f_kick = _load_font(int((20 if is_portrait else 22) * s), bold=True)
    f_hl = _load_font(int((40 if is_portrait else 48) * s), bold=True)
    f_badge = _load_font(int((22 if is_portrait else 24) * s), bold=True)
    f_card = _load_font(int((24 if is_portrait else 26) * s), bold=True)

    # Top title block
    pad_x = int(rw * 0.065)
    top_y = int(rh * (0.14 if is_portrait else 0.11))
    d.text((pad_x, top_y), "CHRONOLOGY  •  HOW IT UNFOLDED", font=f_kick, fill=(250, 204, 21, 245))
    d.text((pad_x, top_y + int(32 * s)), str(headline or "KEY TIMELINE").upper()[:40], font=f_hl, fill=(255, 255, 255, 255))

    prog = _ease_out_cubic(min(1.0, t / max(0.7, dur * 0.75)))
    active_idx = min(2, int(prog * 3.0))

    if not is_portrait:
        # 3 crisp side-by-side glass milestone cards connected by a glowing timeline rail
        rail_y = int(rh * 0.34)
        card_top = int(rh * 0.40)
        card_h = int(rh * 0.35)
        gap = int(28 * s)
        card_w = (rw - pad_x * 2 - gap * 2) // 3
        d.line((pad_x + card_w // 2, rail_y, rw - pad_x - card_w // 2, rail_y), fill=(255, 255, 255, 55), width=max(3, int(4 * s)))
        fill_x = int(pad_x + card_w // 2 + (rw - pad_x * 2 - card_w) * prog)
        d.line((pad_x + card_w // 2, rail_y, fill_x, rail_y), fill=(*WTB_RED, 255), width=max(4, int(6 * s)))

        for i in range(3):
            x0 = pad_x + i * (card_w + gap)
            cx_n = x0 + card_w // 2
            is_act = (i <= active_idx)
            node_col = WTB_RED if is_act else (71, 85, 105)
            d.ellipse((cx_n - int(14 * s), rail_y - int(14 * s), cx_n + int(14 * s), rail_y + int(14 * s)), fill=(*node_col, 255), outline=(255, 255, 255, 235), width=max(2, int(3 * s)))
            d.line((cx_n, rail_y + int(14 * s), cx_n, card_top), fill=(*node_col, 200), width=max(2, int(2 * s)))

            out_col = (*WTB_RED, 220) if i == active_idx else (255, 255, 255, 52)
            bg_col = (18, 28, 48, 240) if is_act else (12, 18, 30, 195)
            d.rounded_rectangle((x0, card_top, x0 + card_w, card_top + card_h), radius=int(16 * s), fill=bg_col, outline=out_col, width=max(2, int(2.5 * s)))
            # Badge pill
            d.rounded_rectangle((x0 + int(22 * s), card_top + int(22 * s), x0 + int(148 * s), card_top + int(56 * s)), radius=int(8 * s), fill=(*node_col, 235))
            d.text((x0 + int(34 * s), card_top + int(26 * s)), badges[i][:10], font=f_badge, fill=(255, 255, 255, 255))
            # Milestone text
            c_lines = _wrap_lines_px(d, parts[i].capitalize(), f_card, card_w - int(44 * s), max_lines=4)
            ty = card_top + int(78 * s)
            for ln in c_lines:
                d.text((x0 + int(22 * s), ty), ln, font=f_card, fill=(242, 246, 252, 250))
                ty += int(36 * s)
    else:
        # Vertical 3 stacked cards in upper-middle portrait zone (above PiP)
        card_w = rw - pad_x * 2
        card_h = int(rh * 0.095)
        y_start = int(rh * 0.24)
        gap_y = int(18 * s)
        for i in range(3):
            y0 = y_start + i * (card_h + gap_y)
            is_act = (i <= active_idx)
            node_col = WTB_RED if is_act else (71, 85, 105)
            d.rounded_rectangle((pad_x, y0, pad_x + card_w, y0 + card_h), radius=int(14 * s), fill=(15, 24, 42, 235), outline=(*node_col, 210), width=max(2, int(2 * s)))
            d.rounded_rectangle((pad_x + int(16 * s), y0 + int(16 * s), pad_x + int(126 * s), y0 + int(48 * s)), radius=int(8 * s), fill=(*node_col, 235))
            d.text((pad_x + int(26 * s), y0 + int(20 * s)), badges[i][:10], font=f_badge, fill=(255, 255, 255, 255))
            c_lines = _wrap_lines_px(d, parts[i].capitalize(), f_card, card_w - int(160 * s), max_lines=2)
            ty = y0 + int(18 * s)
            for ln in c_lines:
                d.text((pad_x + int(144 * s), ty), ln, font=f_card, fill=(244, 248, 255, 250))
                ty += int(32 * s)

    out = Image.alpha_composite(bg, layer).convert("RGB")
    return out.resize((w, h), Image.Resampling.LANCZOS) if ss > 1.0 else out


def render_3d_compare_frame(
    w: int,
    h: int,
    t: float,
    dur: float = 3.5,
    headline: str = "HEAD TO HEAD",
    sentence: str = "",
    supersample: float = 1.0,
    backdrop_im=None,
) -> Image.Image:
    """V137 Broadcast Split-Screen Comparison Arena: real populated left/right cards (never empty boxes)."""
    ss = max(1.0, min(2.0, float(supersample)))
    rw, rh = int(round(w * ss)), int(round(h * ss))
    is_portrait = rh > rw
    s = min(rw, rh) / 1080.0
    bg = _editorial_studio_bg(rw, rh, accent=(56, 189, 248), backdrop_im=backdrop_im)
    layer = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    clean_s = re.sub(r"\s+", " ", str(sentence or headline or "")).strip()
    left_lbl, right_lbl = "SIDE A", "SIDE B"
    left_body, right_body = clean_s, ""
    m = re.search(r"([A-Z][A-Za-z0-9\s]{1,18})\s+(?:vs\.?|versus|against|beats|outpaces)\s+([A-Z][A-Za-z0-9\s]{1,18})", clean_s)
    if m:
        left_lbl = m.group(1).strip().upper()[:18]
        right_lbl = m.group(2).strip().upper()[:18]
    else:
        _st = {"the", "this", "that", "with", "from", "when", "what", "while", "after", "before", "however"}
        caps = [c.upper() for c in re.findall(r"\b[A-Z][a-zA-Z]{2,}\b", clean_s) if c.lower() not in _st]
        uniq_c = list(dict.fromkeys(caps))
        if len(uniq_c) >= 2:
            left_lbl, right_lbl = uniq_c[0][:18], uniq_c[1][:18]
        elif len(uniq_c) == 1:
            left_lbl, right_lbl = uniq_c[0][:18], "GLOBAL IMPACT"

    # Split sentence cleanly into left & right supporting context
    halves = re.split(r"\b(?:while|whereas|but|versus|vs\.?|against|however)\b|;", clean_s, maxsplit=1, flags=re.I)
    if len(halves) == 2 and len(halves[0].split()) >= 3 and len(halves[1].split()) >= 3:
        left_body, right_body = halves[0].strip().capitalize(), halves[1].strip().capitalize()
    else:
        ws = clean_s.split()
        mid = max(2, len(ws) // 2)
        left_body = " ".join(ws[:mid]).capitalize()
        right_body = " ".join(ws[mid:]).capitalize() or "Direct strategic counter-effect."

    f_kick = _load_font(int((20 if is_portrait else 22) * s), bold=True)
    f_hl = _load_font(int((38 if is_portrait else 46) * s), bold=True)
    f_side = _load_font(int((32 if is_portrait else 38) * s), bold=True)
    f_body = _load_font(int((24 if is_portrait else 28) * s), bold=False)
    f_vs = _load_font(int((30 if is_portrait else 36) * s), bold=True)

    pad_x = int(rw * 0.055)
    top_y = int(rh * (0.14 if is_portrait else 0.10))
    d.text((pad_x, top_y), "STRATEGIC COMPARISON", font=f_kick, fill=(250, 204, 21, 245))
    d.text((pad_x, top_y + int(30 * s)), str(headline or "HEAD TO HEAD").upper()[:40], font=f_hl, fill=(255, 255, 255, 255))

    enter = _ease_out_cubic(min(1.0, t / 0.40))
    gap = int(42 * s)
    cw = (rw - pad_x * 2 - gap) // 2
    ch = int(rh * (0.30 if is_portrait else 0.50))
    cy = int(rh * (0.24 if is_portrait else 0.27))

    lx = pad_x - int((1.0 - enter) * 60 * s)
    rx = pad_x + cw + gap + int((1.0 - enter) * 60 * s)

    # Left Card (Steel Blue)
    d.rounded_rectangle((lx, cy, lx + cw, cy + ch), radius=int(18 * s), fill=(12, 26, 48, 238), outline=(56, 189, 248, 215), width=max(2, int(2.5 * s)))
    d.rounded_rectangle((lx, cy, lx + cw, cy + int(8 * s)), radius=int(3 * s), fill=(56, 189, 248, 255))
    d.text((lx + int(28 * s), cy + int(28 * s)), left_lbl, font=f_side, fill=(125, 211, 252, 255))
    d.line((lx + int(28 * s), cy + int(82 * s), lx + cw - int(28 * s), cy + int(82 * s)), fill=(56, 189, 248, 80), width=1)
    ty = cy + int(102 * s)
    for ln in _wrap_lines_px(d, left_body, f_body, cw - int(56 * s), max_lines=5):
        d.text((lx + int(28 * s), ty), ln, font=f_body, fill=(238, 244, 252, 250))
        ty += int(38 * s)

    # Right Card (Crimson Red)
    d.rounded_rectangle((rx, cy, rx + cw, cy + ch), radius=int(18 * s), fill=(34, 14, 24, 238), outline=(*WTB_RED, 220), width=max(2, int(2.5 * s)))
    d.rounded_rectangle((rx, cy, rx + cw, cy + int(8 * s)), radius=int(3 * s), fill=(*WTB_RED, 255))
    d.text((rx + int(28 * s), cy + int(28 * s)), right_lbl, font=f_side, fill=(252, 165, 165, 255))
    d.line((rx + int(28 * s), cy + int(82 * s), rx + cw - int(28 * s), cy + int(82 * s)), fill=(*WTB_RED, 90), width=1)
    ty = cy + int(102 * s)
    for ln in _wrap_lines_px(d, right_body, f_body, cw - int(56 * s), max_lines=5):
        d.text((rx + int(28 * s), ty), ln, font=f_body, fill=(238, 244, 252, 250))
        ty += int(38 * s)

    # Central VS Medallion
    vx, vy, vr = rw // 2, cy + ch // 2, int(38 * s)
    d.ellipse((vx - vr, vy - vr, vx + vr, vy + vr), fill=(*WTB_RED, 255), outline=(255, 255, 255, 245), width=max(2, int(3 * s)))
    vw = d.textlength("VS", font=f_vs)
    d.text((vx - vw / 2, vy - int(20 * s)), "VS", font=f_vs, fill=(255, 255, 255, 255))

    out = Image.alpha_composite(bg, layer).convert("RGB")
    return out.resize((w, h), Image.Resampling.LANCZOS) if ss > 1.0 else out


# ===========================================================================
# V142 REFERENCE-GRADE POLAROID-GLOBE DOCUMENTARY OVERLAYS (HKR / VOX STYLE)
# ===========================================================================
from PIL import ImageEnhance
WTB_ORANGE = (255, 142, 36)
WTB_GOLD = (245, 196, 56)
POLAROID_CREAM = (236, 231, 218)


def draw_glass_pip_card(im: Image.Image, evidence_im: Image.Image, label: str = "WORLD TALK BRIEF", t: float = 0.0) -> Image.Image:
    """V142 Archival Polaroid Documentary Card: tilted cream Polaroid with soft 3D shadow floating cleanly over the 3D Globe."""
    w, h = im.size
    is_portrait = h > w
    s = min(w, h) / 1080.0
    if is_portrait:
        card_w = int(w * 0.62)
        photo_h = int(card_w * 0.66)
    else:
        card_w = int(w * 0.27)
        photo_h = int(card_w * 0.64)
    pad_side = max(10, int(18 * s))
    pad_top = max(10, int(18 * s))
    pad_bot = max(46, int(74 * s))
    total_w = card_w + pad_side * 2
    total_h = photo_h + pad_top + pad_bot

    enter = _ease_out_back(min(1.0, max(0.0, t / 0.34))) if t < 0.34 else 1.0
    scale_p = 0.86 + 0.14 * enter
    alpha_p = min(1.0, max(0.0, t / 0.18)) if t < 0.18 else 1.0

    # Build Polaroid card on its own RGBA canvas so we can rotate cleanly with soft shadow
    card = Image.new("RGBA", (total_w, total_h), (0, 0, 0, 0))
    cd = ImageDraw.Draw(card)
    cd.rounded_rectangle((0, 0, total_w - 1, total_h - 1), radius=max(4, int(6 * s)), fill=(*POLAROID_CREAM, 255))
    # Subtle archival paper inner bevel
    cd.rounded_rectangle((1, 1, total_w - 2, total_h - 2), radius=max(4, int(6 * s)), outline=(205, 198, 182, 220), width=max(1, int(2 * s)))

    ev_pil = evidence_im if isinstance(evidence_im, Image.Image) else Image.fromarray(np.asarray(evidence_im, dtype=np.uint8))
    fitted = ImageOps.fit(ev_pil.convert("RGB"), (card_w, photo_h), method=Image.Resampling.LANCZOS, centering=(0.5, 0.28))
    fitted = ImageEnhance.Contrast(fitted).enhance(1.12)
    fitted = ImageEnhance.Color(fitted).enhance(1.10)
    card.paste(fitted.convert("RGBA"), (pad_side, pad_top))
    cd.rectangle((pad_side, pad_top, pad_side + card_w - 1, pad_top + photo_h - 1), outline=(35, 38, 46, 160), width=max(1, int(2 * s)))

    clean_lbl = re.sub(r"\b(BBC|REUTERS|RT|CBS|NBC|AL JAZEERA|FRANCE 24|DESANTA|CNN|FOX|FORBES|CGTN)\b", "", (label or "").upper()).strip()
    clean_lbl = re.sub(r"\s+", " ", clean_lbl)[:26] or "WORLD TALK BRIEF"
    f_cap = _load_font(int((30 if is_portrait else 24) * s), bold=True)
    f_sub = _load_font(int((17 if is_portrait else 15) * s), bold=False)
    cap_y = pad_top + photo_h + int(14 * s)
    cd.text((pad_side + int(4 * s), cap_y), clean_lbl, font=f_cap, fill=(22, 24, 30, 255))
    cd.text((pad_side + int(4 * s), cap_y + int((34 if is_portrait else 27) * s)), "WORLD TALK BRIEF ARCHIVE", font=f_sub, fill=(95, 92, 84, 235))

    # Crisp circular WTB dark stamp in bottom-right of Polaroid margin
    st_r = max(12, int(18 * s))
    st_cx = total_w - pad_side - st_r - int(2 * s)
    st_cy = pad_top + photo_h + pad_bot // 2
    cd.ellipse((st_cx - st_r, st_cy - st_r, st_cx + st_r, st_cy + st_r), fill=(24, 28, 36, 245))
    f_wtb = _load_font(max(9, int(11 * s)), bold=True)
    wtb_w = cd.textlength("WTB", font=f_wtb)
    cd.text((st_cx - wtb_w / 2.0, st_cy - int(6 * s)), "WTB", font=f_wtb, fill=(245, 242, 234, 255))

    # Scale for pop-in + gentle archival tilt (-2.4 deg)
    if abs(scale_p - 1.0) > 0.005:
        nw = max(40, int(total_w * scale_p))
        nh = max(40, int(total_h * scale_p))
        card = card.resize((nw, nh), Image.Resampling.BILINEAR)
    tilt = -2.2 if (hash(clean_lbl) % 2 == 0) else 2.0
    card_rot = card.rotate(tilt, resample=Image.Resampling.BICUBIC, expand=True)

    # Drop shadow
    sh_alpha = card_rot.split()[-1].point(lambda v: int(v * 0.72))
    sh_img = Image.new("RGBA", card_rot.size, (0, 0, 0, 255))
    sh_img.putalpha(sh_alpha)
    sh_img = sh_img.filter(ImageFilter.GaussianBlur(radius=max(8, int(18 * s))))

    slide_dy = int((1.0 - min(1.0, enter)) * 38 * s)
    if is_portrait:
        # Float cleanly over upper-center above the globe horizon (exact PhUy2dFrwY4 framing!)
        px = (w - card_rot.width) // 2
        py = int(h * 0.078) + slide_dy
    else:
        px = w - card_rot.width - int(w * 0.045)
        py = int(h * 0.14) + slide_dy

    if alpha_p < 0.99:
        card_rot.putalpha(card_rot.split()[-1].point(lambda v: int(v * alpha_p)))
        sh_img.putalpha(sh_img.split()[-1].point(lambda v: int(v * alpha_p)))

    out = im.convert("RGBA")
    out.alpha_composite(sh_img, (px + int(6 * s), py + int(16 * s)))
    out.alpha_composite(card_rot, (px, py))
    return out.convert("RGB")


def draw_red_impact_stat(im: Image.Image, number_str: str, subtitle: str = "", kicker: str = "", has_pip: bool = False, t_since_appear: float = 1.0) -> Image.Image:
    """V142 Clean Editorial Gold/White Stat Overlay (exact reference documentary style, zero clunky boxes)."""
    if isinstance(number_str, dict):
        if not subtitle:
            subtitle = str(number_str.get("label") or "")
        number_str = str(number_str.get("display") or number_str.get("raw") or "")
    if not number_str or str(number_str).strip().startswith("{"):
        return im
    w, h = im.size
    is_portrait = h > w
    s = min(w, h) / 1080.0
    pop = _ease_out_back(min(1.0, max(0.0, t_since_appear / 0.34)))
    eff_s = s * (0.82 + 0.18 * pop)

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f_num = _load_font(int((134 if is_portrait else 118) * eff_s), bold=True)
    f_sub = _load_font(int((36 if is_portrait else 30) * s), bold=True)
    f_kick = _load_font(int((24 if is_portrait else 20) * s), bold=True)

    num_txt = str(number_str).strip()
    nw = d.textlength(num_txt, font=f_num)
    sub_txt = subtitle.strip()[:34] if subtitle else ""
    sub_w = d.textlength(sub_txt, font=f_sub) if sub_txt else 0

    cx = w / 2.0 if is_portrait else (w * 0.28 if has_pip else w * 0.50)
    base_y = int(h * (0.50 if has_pip else 0.14)) if is_portrait else int(h * 0.13)

    # Subtle radial dark readability scrim behind stat (never a heavy bordered rectangle)
    scrim_w = int(max(nw, sub_w, 320 * s) + 90 * s)
    scrim_h = int((210 if sub_txt else 155) * s)
    sc = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sc).rounded_rectangle(
        (int(cx - scrim_w / 2), base_y - int(42 * s), int(cx + scrim_w / 2), base_y + scrim_h),
        radius=int(36 * s),
        fill=(4, 8, 16, 138),
    )
    layer.alpha_composite(sc.filter(ImageFilter.GaussianBlur(radius=int(24 * s))))

    if kicker:
        kw = d.textlength(kicker.upper(), font=f_kick)
        d.text((cx - kw / 2.0, base_y - int(30 * s)), kicker.upper(), font=f_kick, fill=(*WTB_GOLD, 245))
    nx = cx - nw / 2.0
    for ox, oy in [(-4, 5), (4, 5), (0, 8)]:
        d.text((nx + ox, base_y + oy), num_txt, font=f_num, fill=(0, 0, 0, 225))
    d.text((nx, base_y), num_txt, font=f_num, fill=(*WTB_GOLD, 255))
    if sub_txt:
        sx = cx - sub_w / 2.0
        for ox, oy in [(-2, 3), (2, 3), (0, 4)]:
            d.text((sx + ox, base_y + int(134 * s) + oy), sub_txt, font=f_sub, fill=(0, 0, 0, 220))
        d.text((sx, base_y + int(134 * s)), sub_txt, font=f_sub, fill=(*WHITE, 252))
    return Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB")


def draw_kinetic_top_captions(im: Image.Image, cues: list, t: float, accent_color: tuple = WTB_ORANGE, y_ratio: float = 0.77) -> Image.Image:
    """V142 Clean Reference Orange-Highlight Subtitles (exact PhUy2dFrwY4 look: crisp white text + glowing orange active word, zero bulky boxes)."""
    cue = next((c for c in cues if c["start"] - 0.04 <= t <= c["end"] + 0.08), None)
    if not cue:
        return im
    w, h = im.size
    s = w / 1080.0
    raw_txt = str(cue.get("text") or "").strip()
    words = raw_txt.split()
    if not words:
        return im

    timed = cue.get("words") or []
    if timed and len(timed) == len(words):
        active_idx = 0
        for i_w, tw in enumerate(timed):
            if float(tw.get("start", 0.0)) <= t:
                active_idx = i_w
    else:
        dur = max(0.15, float(cue["end"]) - float(cue["start"]))
        active_idx = min(len(words) - 1, int(max(0.0, min(0.999, (t - float(cue["start"])) / dur)) * len(words)))

    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = _load_font(int(48 * s), bold=True)
    space_w = d.textlength(" ", font=f) + int(2 * s)
    max_w = w * 0.84

    lines, cur, cur_w = [], [], 0.0
    for idx, wd in enumerate(words):
        ww = d.textlength(wd, font=f)
        if cur and cur_w + space_w + ww > max_w:
            lines.append(cur)
            cur, cur_w = [(idx, wd, ww)], ww
        else:
            cur.append((idx, wd, ww))
            cur_w += (space_w if len(cur) > 1 else 0.0) + ww
    if cur:
        lines.append(cur)

    line_h = int(60 * s)
    total_h = len(lines) * line_h
    # Clean lower-center placement (matches PhUy2dFrwY4 at ~76% height, safely above YouTube Shorts UI!)
    y = int(h * float(y_ratio) - total_h / 2.0)

    # Subtle soft dark gradient behind subtitle line only
    sc = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sc).rounded_rectangle(
        (int(w * 0.08), y - int(18 * s), int(w * 0.92), y + total_h + int(14 * s)),
        radius=int(24 * s),
        fill=(0, 0, 0, 105),
    )
    layer.alpha_composite(sc.filter(ImageFilter.GaussianBlur(radius=int(18 * s))))

    hi_col = WTB_ORANGE if accent_color == WTB_RED else accent_color
    for line in lines:
        lw = sum(item[2] for item in line) + space_w * max(0, len(line) - 1)
        x = (w - lw) / 2.0
        for idx, wd, ww in line:
            col = hi_col if idx == active_idx else WHITE
            for ox, oy in [(-3, 3), (3, 3), (0, 5), (-2, -2), (2, -2)]:
                d.text((x + ox, y + oy), wd, font=f, fill=(0, 0, 0, 238))
            d.text((x, y), wd, font=f, fill=(*col, 255))
            x += ww + space_w
        y += line_h
    return Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB")


def draw_editorial_info_overlay(
    im: Image.Image,
    headline: str = "",
    summary: str = "",
    kicker: str = "WORLD TALK BRIEF",
    t: float = 1.0,
) -> Image.Image:
    """V142 Minimalist Documentary Top Header (exact PhUy2dFrwY4 look: gold kicker + bold white headline over soft top scrim)."""
    hl = re.sub(r"\s+", " ", str(headline or "")).strip()[:48]
    if not hl:
        return im
    if str(kicker or "").strip().lower() == hl.lower():
        kicker = "WORLD TALK BRIEF"
    w, h = im.size
    is_portrait = h > w
    s = min(w, h) / 1080.0
    slide = _ease_out_cubic(min(1.0, max(0.0, t / 0.30)))
    dy = int((1.0 - slide) * 20 * s)

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    # Soft top readability scrim (no boxy border!)
    scrim_h = int(h * (0.20 if is_portrait else 0.18))
    for yi in range(scrim_h):
        a = int(175 * ((1.0 - yi / max(1, scrim_h)) ** 1.45) * slide)
        d.line((0, yi, w, yi), fill=(4, 8, 16, a))

    f_kick = _load_font(int((24 if is_portrait else 20) * s), bold=True)
    f_hl = _load_font(int((52 if is_portrait else 44) * s), bold=True)
    kick_txt = str(kicker or "WORLD TALK BRIEF").upper()[:28]

    if is_portrait:
        ky = int(h * 0.048) + dy
        kw = d.textlength(kick_txt, font=f_kick)
        d.text(((w - kw) / 2.0, ky), kick_txt, font=f_kick, fill=(*WTB_GOLD, int(248 * slide)))
        lines = _wrap_lines_px(d, hl, f_hl, int(w * 0.86), max_lines=2)
        hy = ky + int(34 * s)
        for ln in lines:
            lw = d.textlength(ln, font=f_hl)
            lx = (w - lw) / 2.0
            for ox, oy in [(-3, 4), (3, 4), (0, 6)]:
                d.text((lx + ox, hy + oy), ln, font=f_hl, fill=(0, 0, 0, int(225 * slide)))
            d.text((lx, hy), ln, font=f_hl, fill=(*WHITE, int(252 * slide)))
            hy += int(58 * s)
    else:
        lx = int(w * 0.045)
        ky = int(h * 0.045) + dy
        d.text((lx, ky), kick_txt, font=f_kick, fill=(*WTB_GOLD, int(248 * slide)))
        hy = ky + int(28 * s)
        for ox, oy in [(-2, 3), (2, 3), (0, 5)]:
            d.text((lx + ox, hy + oy), hl, font=f_hl, fill=(0, 0, 0, int(220 * slide)))
        d.text((lx, hy), hl, font=f_hl, fill=(*WHITE, int(252 * slide)))
    return Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB")
