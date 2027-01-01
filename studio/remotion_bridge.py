"""V145 Remotion 3D Master Documentary Bridge (16:9 Long-Form + Native 9:16 Face-Safe Shorts).

Combines:
  - All 8 Nitish Rajput / HKR / Vox dynamic 3D visual archetypes (polaroid_globe, polaroid_collage,
    broll_cinema, step_chain, document_highlight, timeline_track, actor_split, outro)
  - Color-coded emotion mood lighting (conflict, economy, tech, history, briefing)
  - OpenCV face-centered CSS objectPosition so faces are NEVER cropped in 9:16 or 16:9
  - Full 4-layer cinema sound design (4-stage dynamic music arc, strategic silence drops,
    DSLR camera_click, paper_rustle, marker_scratch, radar_ping, teletype_tick, riser_boom)
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from PIL import Image

from . import audio_engine, v120_geonews_map_cinema as v120, wtb_brand


def remotion_available(repo_root=None) -> bool:
    root = Path(repo_root or Path(__file__).resolve().parent.parent)
    rem_dir = root / "remotion_studio"
    return (
        (rem_dir / "package.json").exists()
        and (rem_dir / "node_modules").exists()
        and shutil.which("npx") is not None
    )


def _detect_face_css_pos(img_path: Path) -> str:
    """Returns CSS object-position centered on any detected face so 9:16/16:9 NEVER cuts off faces."""
    try:
        from .v98_cinema_fx import detect_face_focus_center
        with Image.open(img_path) as im:
            im_rgb = im.convert("RGB")
            cx, cy = detect_face_focus_center(im_rgb)
            px = max(18, min(82, int(round(cx * 100))))
            py = max(14, min(68, int(round(cy * 100))))
            return f"{px}% {py}%"
    except Exception:
        return "50% 24%"


def _detect_story_mood(title: str, dossier: dict) -> str:
    txt = f"{title} {(dossier or {}).get('topic', '')} {(dossier or {}).get('category', '')}".lower()
    if any(k in txt for k in ("war", "missile", "strike", "attack", "military", "nato", "invasion", "conflict", "troops")):
        return "conflict"
    if any(k in txt for k in ("ai", "chip", "semiconductor", "space", "nasa", "rocket", "cyber", "quantum", "tech")):
        return "tech"
    if any(k in txt for k in ("dollar", "oil", "sanction", "tariff", "bank", "economy", "market", "inflation", "trade", "billion")):
        return "economy"
    if any(k in txt for k in ("history", "empire", "decade", "century", "cold war")):
        return "history"
    return "briefing"


def _extract_years(text: str) -> list[str]:
    yrs = sorted({m.group(0) for m in re.finditer(r"\b(19[5-9]\d|20[0-2]\d)\b", text or "")})
    if len(yrs) >= 3:
        return yrs[-5:]
    if len(yrs) == 2:
        y0, y1 = int(yrs[0]), int(yrs[1])
        if 2 <= y1 - y0 <= 6:
            return [str(y) for y in range(y0, y1 + 1)][:5]
    return []


def _pick_scene_type(beat: dict, idx: int, places: list, assets: list, years: list, is_short: bool, prev_scene: str = "", globe_used: int = 0) -> str:
    """V149 Visual Director: Real HD documentary footage/photos + editorial cards FIRST; strict Globe cap (max 1 Short / max 2 Long)."""
    if beat.get("is_outro") or beat.get("is_cta"):
        return "outro"
    vis_kind = str((beat.get("visual") or {}).get("kind") or "").lower()
    nar = str(beat.get("narration") or "").lower()
    max_globes = 1 if is_short else 2

    if prev_scene != "document_highlight" and (
        vis_kind == "evidence"
        or any(k in nar for k in ("according to", "document", "report revealed", "court filing", "leaked", "official statement", "classified", "warning", "advisory"))
    ):
        return "document_highlight"
    if prev_scene != "timeline_track" and years and (
        vis_kind == "timeline"
        or len(years) >= 3
        or any(k in nar for k in ("year", "since 20", "timeline", "decade", "by 202", "history", "began in"))
    ):
        return "timeline_track"
    if prev_scene != "actor_split" and len(places) >= 2 and any(
        k in nar for k in ("against", "versus", "involving", "coalition", "alliance", "tensions", "sanctions", "border", "conflict", "talks", "summit", "trade", "rival", "powers")
    ):
        return "actor_split"
    if prev_scene != "polaroid_collage" and len(assets) >= 2 and idx > 0 and idx % 3 == 2:
        return "polaroid_collage"
    if not is_short and prev_scene != "step_chain" and idx > 0 and idx % 4 == 3 and len(assets) >= 2:
        return "step_chain"
    # Strict Globe Cap: at most 1 strategic globe in Shorts (cold open if geo), max 2 in Long-Form (never repetitive!)
    if globe_used < max_globes and places and prev_scene != "polaroid_globe":
        if is_short and idx == 0:
            return "polaroid_globe"
        if not is_short and (idx == 0 or (idx >= 5 and vis_kind == "globe")):
            return "polaroid_globe"
    if assets:
        return "broll_cinema"
    return "document_highlight" if prev_scene != "document_highlight" else "broll_cinema"


def export_remotion_props(
    beats: list,
    dossier: dict,
    audio_by_id: dict,
    out_json: str | Path,
    *,
    title: str = "World Talk Brief",
    fps: int = 30,
    is_short: bool = False,
    repo_root=None,
) -> tuple[Path, Path, list[dict], list[float]]:
    """Exports staged assets + V145 DocumentaryProps JSON + synced SFX cues + strategic silence music_drops."""
    root = Path(repo_root or Path(__file__).resolve().parent.parent)
    rem_dir = root / "remotion_studio"
    run_tag = f"{'short' if is_short else 'long'}_{int(time.time())}"
    media_stage = rem_dir / "public" / "media" / run_tag
    media_stage.mkdir(parents=True, exist_ok=True)

    raw_facts = (dossier.get("facts") if isinstance(dossier, dict) else None) or []
    facts_map = (
        {f.get("id"): f for f in raw_facts if isinstance(f, dict) and f.get("id")}
        if isinstance(raw_facts, list)
        else (raw_facts if isinstance(raw_facts, dict) else {})
    )

    mood = _detect_story_mood(title, dossier or {})
    rem_beats = []
    sfx_events = [{"time": 0.04, "kind": "braam" if mood == "conflict" else "impact_boom", "gain": 0.82}]
    music_drops: list[float] = []
    elapsed = 0.0
    prev_scene = ""
    globe_used = 0
    climax_idx = max(2, int(len(beats or []) * 0.72))

    # V150: Build story-wide unique photo pool so no beat ever sits frozen on a single photo for 10+ seconds
    _story_photo_pool = []
    _pool_seen = set()
    for _b in (beats or []):
        for _a in ([_b.get("asset")] + list(_b.get("extra_assets") or [])):
            if isinstance(_a, dict) and _a.get("kind") == "photo" and _a.get("path"):
                _ps = str(_a["path"])
                if _ps not in _pool_seen and Path(_ps).exists():
                    _pool_seen.add(_ps)
                    _story_photo_pool.append(_a)

    for idx, beat in enumerate(beats or []):
        dur = float(beat.get("duration") or 5.0)
        nframes = max(fps, int(round(dur * fps)))
        dur_exact = nframes / float(fps)
        beat["duration"] = dur_exact

        vis = beat.get("visual") or {}
        headline = str(vis.get("headline") or beat.get("chapter") or title).strip()
        narration = str(beat.get("narration") or "").strip()

        raw_assets = []
        if isinstance(beat.get("asset"), dict) and beat["asset"].get("path"):
            raw_assets.append(beat["asset"])
        for ea in beat.get("extra_assets") or []:
            if isinstance(ea, dict) and ea.get("path"):
                raw_assets.append(ea)
        # V150: If beat has < 3 shots (and is >= 5s), top up with fresh distinct photos from the story pool for crisp 3s documentary cuts
        if len(raw_assets) < 3 and dur >= 5.0 and _story_photo_pool and not (beat.get("is_outro") or beat.get("is_cta")):
            _cur_p = {str(a.get("path")) for a in raw_assets if isinstance(a, dict)}
            _start_off = (idx * 2) % len(_story_photo_pool)
            for _k in range(len(_story_photo_pool)):
                _cand = _story_photo_pool[(_start_off + _k) % len(_story_photo_pool)]
                if str(_cand.get("path")) not in _cur_p:
                    raw_assets.append(_cand)
                    _cur_p.add(str(_cand.get("path")))
                    if len(raw_assets) >= 3:
                        break

        staged_assets = []
        seen_src = set()
        for a_i, asset in enumerate(raw_assets[:6]):
            src_p = Path(str(asset["path"]))
            if not src_p.exists() or str(src_p) in seen_src:
                continue
            seen_src.add(str(src_p))
            kind = "footage" if asset.get("kind") == "footage" else "photo"
            ext = src_p.suffix.lower() or (".mp4" if kind == "footage" else ".jpg")
            dst_name = f"b{idx:02d}_{a_i}{ext}"
            dst_p = media_stage / dst_name
            try:
                shutil.copy2(src_p, dst_p)
                face_pos = _detect_face_css_pos(dst_p) if kind == "photo" else "50% 25%"
                staged_assets.append({
                    "src": f"media/{run_tag}/{dst_name}",
                    "kind": kind,
                    "label": str(asset.get("label") or headline)[:36],
                    "facePos": face_pos,
                })
            except Exception:
                continue

        geo_text = f"{headline} {narration}"
        raw_places = v120.detect_places_from_text(geo_text, max_places=3, allow_fallback=False)
        places = [
            {"name": str(p.get("name") or "GLOBAL"), "lat": float(p.get("lat") or 20.0), "lon": float(p.get("lon") or 0.0)}
            for p in (raw_places or [])[:2]
            if isinstance(p, dict)
        ]
        actors = [str(p.get("name") or "").title() for p in (raw_places or [])[:3] if isinstance(p, dict) and p.get("name")]

        ev_quotes = [
            str(e.get("text") or e.get("quote") or "").strip()
            for fid in (beat.get("fact_ids") or [])
            for e in ((facts_map.get(fid) or {}).get("evidence") or [])
            if isinstance(e, dict)
        ]
        ev_text = " ".join(ev_quotes) or narration
        fig = wtb_brand.find_verified_figure(f"{headline} {narration}", ev_text)
        stat_obj = (
            {"display": str(fig.get("display") or fig.get("raw") or ""), "label": str(fig.get("label") or "")[:28]}
            if isinstance(fig, dict) and (fig.get("display") or fig.get("raw"))
            else None
        )
        years = _extract_years(f"{headline} {narration} {ev_text}")

        aud_meta = (audio_by_id or {}).get(beat.get("id")) or {"duration": dur_exact}
        if is_short:
            raw_cues = wtb_brand.caption_cues_for_shorts(narration, aud_meta, dur_exact, max_words=4)
            captions = [
                {
                    "start": float(c["start"]),
                    "end": float(c["end"]),
                    "show_until": float(c["end"]) + 0.06,
                    "words": c.get("words") or [{"text": w, "start": float(c["start"]), "end": float(c["end"])} for w in str(c.get("text") or "").split()],
                }
                for c in raw_cues
            ]
        else:
            captions = wtb_brand.build_caption_chunks(narration, aud_meta, dur_exact, max_words=6)

        scene_type = _pick_scene_type(beat, idx, places, staged_assets, years, is_short, prev_scene=prev_scene, globe_used=globe_used)
        if scene_type == "polaroid_globe":
            globe_used += 1
        prev_scene = scene_type

        # V145 Choreographed Cinema Sound Design per Scene Type
        if idx > 0:
            if scene_type == "polaroid_globe":
                sfx_events.append({"time": elapsed, "kind": "radar_ping", "gain": 0.58})
                if staged_assets:
                    sfx_events.append({"time": elapsed + 0.18, "kind": "camera_click", "gain": 0.72})
            elif scene_type == "polaroid_collage":
                for c_i in range(min(3, len(staged_assets))):
                    sfx_events.append({"time": elapsed + 0.15 + c_i * 0.85, "kind": "camera_click", "gain": 0.68})
            elif scene_type == "document_highlight":
                sfx_events.append({"time": elapsed + 0.05, "kind": "paper_rustle", "gain": 0.72})
                sfx_events.append({"time": elapsed + 0.40, "kind": "marker_scratch", "gain": 0.76})
            elif scene_type == "timeline_track":
                sfx_events.append({"time": elapsed + 0.15, "kind": "teletype_tick", "gain": 0.65})
                sfx_events.append({"time": elapsed + 0.85, "kind": "teletype_tick", "gain": 0.60})
                sfx_events.append({"time": elapsed + 1.55, "kind": "typewriter_ding", "gain": 0.56})
            elif scene_type == "actor_split":
                sfx_events.append({"time": elapsed + 0.08, "kind": "radar_ping", "gain": 0.64})
            elif idx == climax_idx:
                sfx_events.append({"time": elapsed, "kind": "braam", "gain": 0.78})
            elif mood == "tech" and idx % 3 == 0:
                sfx_events.append({"time": elapsed, "kind": "glitch", "gain": 0.52})
            else:
                sfx_events.append({"time": elapsed, "kind": "whoosh", "gain": 0.58})

        if scene_type == "broll_cinema" and len(staged_assets) >= 2:
            shot_d = dur_exact / min(6, len(staged_assets))
            for s_i in range(1, min(6, len(staged_assets))):
                sfx_events.append({"time": elapsed + s_i * shot_d, "kind": "camera_click", "gain": 0.56})

        # Strategic Silence Drop + Riser Boom on key stat reveals (capped cleanly so it stays dramatic!)
        if stat_obj and len(music_drops) < 4 and elapsed > 4.0:
            music_drops.append(elapsed + 0.05)
            sfx_events.append({"time": max(0.1, elapsed - 0.55), "kind": "riser_boom", "gain": 0.74})
        elif stat_obj:
            sfx_events.append({"time": elapsed + 0.30, "kind": "data_tick", "gain": 0.72})

        rem_beats.append({
            "id": str(beat.get("id") or f"B{idx:02d}"),
            "chapter": str(beat.get("chapter") or "WORLD TALK BRIEF").upper()[:32],
            "headline": headline[:68],
            "narration": narration,
            "duration": dur_exact,
            "durationInFrames": nframes,
            "sceneType": scene_type,
            "isOutro": scene_type == "outro",
            "isColdOpen": idx == 0,
            "assets": staged_assets,
            "places": places,
            "stat": stat_obj,
            "quote": (ev_quotes[0] if ev_quotes else narration)[:200],
            "years": years,
            "actors": actors,
            "captions": captions,
        })
        elapsed += dur_exact

    payload = {
        "title": title,
        "channelName": "World Talk Brief",
        "fps": fps,
        "isShort": is_short,
        "mood": mood,
        "beats": rem_beats,
    }
    out_json = Path(out_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return out_json, media_stage, sfx_events, music_drops


def render_with_remotion(
    beats: list,
    dossier: dict,
    audio_by_id: dict,
    output_mp4: str | Path,
    cfg: dict,
    *,
    title: str = "World Talk Brief",
    style: str = "think_school",
    is_short: bool = False,
    repo_root=None,
    timeout: int = 7200,
) -> bool:
    """Renders WTBLong169 or WTBShort916 via Remotion CLI + masters synced voice/music/SFX at -14 LUFS."""
    root = Path(repo_root or Path(__file__).resolve().parent.parent)
    if not remotion_available(root):
        return False
    rem_dir = root / "remotion_studio"
    output_mp4 = Path(output_mp4)
    fps = int(cfg.get("fps", 30))
    comp_id = "WTBShort916" if is_short else "WTBLong169"
    props_json = output_mp4.with_suffix(".remotion_props.json")
    raw_mp4 = output_mp4.with_suffix(".remotion_raw.mp4")
    voice_wav = output_mp4.with_suffix(".remotion_voice.wav")
    score_wav = output_mp4.with_suffix(".remotion_score.wav")
    sfx_wav = output_mp4.with_suffix(".remotion_sfx.wav")

    media_stage = None
    try:
        props_path, media_stage, sfx_events, music_drops = export_remotion_props(
            beats, dossier, audio_by_id, props_json, title=title, fps=fps, is_short=is_short, repo_root=root
        )
        req_conc = int(cfg.get("remotion_concurrency", 4))
        eff_conc = max(2, min(req_conc, os.cpu_count() or 2))
        cmd = [
            "npx", "remotion", "render",
            "src/index.ts", comp_id,
            str(raw_mp4.resolve()),
            "--props", str(props_path.resolve()),
            "--codec", "h264",
            "--pixel-format", "yuv420p",
            "--crf", str(cfg.get("remotion_crf", 15)),
            "--image-format", "jpeg",
            "--jpeg-quality", "92",
            "--concurrency", str(eff_conc),
            "--gl", "swangle",
        ]
        t_start = time.time()
        print(f"Remotion 3D Studio V150 (Cinema Director + Real CC0 Audio + 3D): rendering {comp_id} ({len(beats)} scenes @ {fps}fps, conc={eff_conc})...", flush=True)
        res = subprocess.run(cmd, cwd=str(rem_dir), capture_output=True, text=True, timeout=timeout)
        print(f"Remotion 3D Studio finished {comp_id} in {time.time() - t_start:.1f}s (rc={res.returncode})", flush=True)
        if res.returncode != 0 or not raw_mp4.exists() or raw_mp4.stat().st_size < 50_000:
            err_tail = (res.stderr or res.stdout or "")[-600:]
            print(f"Remotion render note ({comp_id} rc={res.returncode}): {err_tail}", flush=True)
            return False

        total_dur = sum(float(b.get("duration") or 5.0) for b in beats)
        audio_engine.build_synced_voice_track(beats, audio_by_id, voice_wav)
        story_mood = _detect_story_mood(title, dossier or {})
        audio_engine.generate_documentary_score(
            score_wav, total_dur + 2.0, style=style, sfx_events=None, is_short=is_short, music_drops=music_drops, mood=story_mood
        )
        try:
            audio_engine.render_sfx_track(sfx_wav, total_dur + 2.0, sfx_events if cfg.get("sfx", True) else [])
        except Exception:
            sfx_wav = None
        audio_engine.master_video_with_sound_design(
            raw_mp4, voice_wav, score_wav, output_mp4,
            is_short=is_short, sfx_wav=sfx_wav,
            sfx_volume=float(cfg.get("sfx_volume", 0.9)),
            score_volume=cfg.get("short_music_volume" if is_short else "music_volume"),
            cinema_master=bool(cfg.get("cinema_master", True)),
        )
        return output_mp4.exists() and output_mp4.stat().st_size > 100_000
    except Exception as exc:
        print(f"Remotion 3D Studio fallback triggered ({exc}); using V142 Python renderer.", flush=True)
        return False
    finally:
        for tmp in (raw_mp4, voice_wav, score_wav, sfx_wav):
            if tmp:
                try:
                    tmp.unlink(missing_ok=True)
                except Exception:
                    pass
        if media_stage and media_stage.exists():
            shutil.rmtree(media_stage, ignore_errors=True)
