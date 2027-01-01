#!/usr/bin/env python3
"""Downloads and normalizes the 26 real CC0 1.0 documentary SFX & BGM tracks from soundza/soundkit."""
import base64
import json
import re
import subprocess
from pathlib import Path

UA = "Mozilla/5.0 (compatible; WTB-Studio/147)"

SFX_MAP = {
    "whoosh_main": "air-whoosh",
    "whoosh_big": "big-whoosh-swipe",
    "whoosh_fast": "quick-air-whoosh",
    "impact_boom": "cinematic-sub-drop",
    "impact_deep": "deep-sub-drop",
    "braam": "cinematic-braam",
    "riser_tension": "cinematic-tension-riser",
    "riser_strings": "cinematic-strings-riser",
    "riser_fast": "accelerating-cinematic-riser",
    "camera_click": "olympus-camera-shutter-click",
    "camera_snap": "camera-shutter-snap",
    "paper_flip": "book-page-flip",
    "paper_rustle": "paper-3",
    "paper_tear": "paper-tear-8",
    "marker_swipe": "fast-cloth-swish",
    "teletype_tick": "mechanical-keyboard-keystroke",
    "typewriter_ding": "typewriter-ding",
    "data_tick": "tick-1",
    "radar_ping": "high-chime-notification",
    "glitch": "digital-glitch-transition",
}

BGM_MAP = {
    "conflict_dark": "cinematic-synth-pad",
    "investigation_pulse": "now-thats-automation",
    "history_piano": "emotional-piano",
    "briefing_arp": "ambient-arp-pad",
    "story_ambient": "where-was-i",
    "shorts_dramatic": "cyberpunk-moonlight-sonata",
}


def curl_get(url: str) -> bytes:
    res = subprocess.run(["curl", "-sSL", "--max-time", "30", "-A", UA, url], capture_output=True)
    return res.stdout if res.returncode == 0 else b""


def normalize_to_mp3(src_bytes: bytes, out_mp3: Path) -> bool:
    tmp = out_mp3.with_suffix(".tmp_raw")
    tmp.write_bytes(src_bytes)
    r = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(tmp), "-ar", "48000", "-ac", "2", "-b:a", "192k", str(out_mp3)],
        capture_output=True,
    )
    tmp.unlink(missing_ok=True)
    return r.returncode == 0 and out_mp3.exists() and out_mp3.stat().st_size > 1000


def fetch_soundza(slug: str, out_mp3: Path) -> bool:
    if out_mp3.exists() and out_mp3.stat().st_size > 1000:
        return True
    ts_txt = curl_get(f"https://raw.githubusercontent.com/soundza/soundkit/main/registry/soundza/sounds/{slug}.ts").decode("utf-8", errors="ignore")
    m_b64 = re.search(r"data:audio/[^;]+;base64,([A-Za-z0-9+/=]+)", ts_txt)
    if m_b64 and normalize_to_mp3(base64.b64decode(m_b64.group(1)), out_mp3):
        return True
    m_dl = re.search(r'download:\s*"([^"]+)"', ts_txt)
    if m_dl:
        raw = curl_get(m_dl.group(1))
        if len(raw) > 1000 and normalize_to_mp3(raw, out_mp3):
            return True
    for ext in ("mp3", "wav"):
        raw = curl_get(f"https://soundza.com/soundkit/{slug}.{ext}")
        if len(raw) > 1000 and normalize_to_mp3(raw, out_mp3):
            return True
    return False


def main():
    root = Path(__file__).resolve().parent.parent
    sfx_dir = root / "assets" / "audio" / "sfx"
    bgm_dir = root / "assets" / "audio" / "bgm"
    sfx_dir.mkdir(parents=True, exist_ok=True)
    bgm_dir.mkdir(parents=True, exist_ok=True)
    ok_sfx = sum(1 for k, slug in SFX_MAP.items() if fetch_soundza(slug, sfx_dir / f"{k}.mp3"))
    ok_bgm = sum(1 for k, slug in BGM_MAP.items() if fetch_soundza(slug, bgm_dir / f"{k}.mp3"))
    (root / "assets" / "audio" / "manifest.json").write_text(
        json.dumps({"license": "CC0 1.0 Universal", "sfx_count": ok_sfx, "bgm_count": ok_bgm}, indent=2),
        encoding="utf-8",
    )
    print(f"CC0 Audio Pack ready: {ok_sfx}/{len(SFX_MAP)} SFX + {ok_bgm}/{len(BGM_MAP)} BGM")


if __name__ == "__main__":
    main()
