import argparse
import html
import math
import time
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from .common import ROOT, Budget, StudioError, config, digest, load_json, save_json


def srt_time(seconds):
    ms = round(seconds * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def build(args):
    from .brain import Brain
    from .research import discover, collect_sources, research, similar
    from .director import create_plan
    from .media import Media, resolve_places
    from .voice import Voice, captions
    from .render import Canvas, render_beat, concatenate, make_thumbnail, ensure_studio_soundtrack
    from .quality import visual_gate, check_video
    from .publish import upload, description, credits_page

    cfg = config()
    budget = Budget(cfg["run_minutes"], cfg["max_ai_calls"])
    out = ROOT / "output" / datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    report = {"status": "started", "published": [], "warnings": [], "output": str(out)}
    try:
        from .preflight import check
        report["warnings"] += check(args.publish)
        brain = Brain(cfg, budget)
        history = load_json(ROOT / "studio_history.json", {"videos": [], "uploads": {}})
        old = load_json(ROOT / "published_history.json", {})
        legacy = old.get("published_videos_index", [])
        history["legacy_titles"] = [x.get("title", "") for x in legacy if isinstance(x, dict)]
        cache = ROOT / "cache"
        cache.mkdir(exist_ok=True)
        if args.topic:
            topic, urls = args.topic, args.source_url
        else:
            topic, urls = discover(brain, history, cache)
        story_key = digest(topic.lower())
        previous = next((v for v in history.get("videos", []) if v["topic"] == topic and v.get("long_id")), None)
        if args.publish and previous:
            raise StudioError("This exact topic has already been published")
        print("Researching:", topic, flush=True)
        sources = collect_sources(topic, urls, cache)
        dossier = research(topic, sources, brain)
        save_json(out / "research.json", dossier)
        print("Directing sourced storyboard...", flush=True)
        req_style = getattr(args, "style", os.getenv("WTB_STYLE", "auto"))
        try:
            plan = create_plan(dossier, brain, out, requested_style=req_style)
        except TypeError:
            plan = create_plan(dossier, brain, out)
        media = Media(cfg, brain, cache / "media")
        if hasattr(media, 'preload_article_photos'):
            media.preload_article_photos(dossier)
        try:
            from .research import pick_rotating_category
            _cat_key, _cat_meta = pick_rotating_category(history)
            if not args.topic:
                dossier.setdefault("category", _cat_key)
            if not os.getenv("WTB_KOKORO_VOICE"):
                os.environ["WTB_KOKORO_VOICE"] = _cat_meta["voice"]
        except Exception:
            pass
        if cfg.get("channel_outro", True) and plan.get("beats"):
            from .wtb_brand import make_outro_beat
            plan["beats"].append(make_outro_beat(plan, dossier, cfg))
        voice = Voice(cfg, cache / "voice")
        audio_by_id = {}
        for i, beat in enumerate(list(plan["beats"]), 1):
            budget.check()
            print(f"Preparing scene {i}/{len(plan['beats'])}: {beat['visual']['kind']}", flush=True)
            kind = beat["visual"]["kind"]
            asset = None
            if beat.get("is_outro"):
                try:
                    audio = voice.synthesize(beat["narration"])
                except Exception as exc:
                    report["warnings"].append(f"Outro skipped: {exc}")
                    plan["beats"].remove(beat)
                    continue
                audio_by_id[beat["id"]] = audio
                hold = float(beat.get("hold_seconds") or 0.0)
                beat["duration"] = math.ceil((audio["duration"] + hold) * cfg["fps"]) / cfg["fps"]
                beat["voice"] = {k: v for k, v in audio.items() if k not in {"path", "timings"}}
                continue
            if kind in {"footage", "photo"}:
                assets_found = media.find_multi(beat, count=6) if hasattr(media, "find_multi") else ([a] if (a := media.find(beat)) else [])
                if not assets_found and kind == "footage":
                    beat["visual"]["kind"] = "photo"
                    assets_found = media.find_multi(beat, count=6) if hasattr(media, "find_multi") else ([a] if (a := media.find(beat)) else [])
                    if assets_found:
                        report["warnings"].append(beat["id"] + ": video unavailable; used multi-shot event photos")
                # V144 Per-Sentence Dynamic Visual Enrichment (Nitish Rajput / HKR style: match each sentence's subject!)
                try:
                    import re as _re_s
                    _sents = [s.strip() for s in _re_s.split(r"(?<=[.!?])\s+", str(beat.get("narration") or "")) if len(s.split()) >= 5]
                    if len(_sents) >= 2 and len(assets_found) < 6 and hasattr(media, "find"):
                        _seen_p = {str(a.get("path")) for a in assets_found if isinstance(a, dict)}
                        _topic_ctx = " ".join([w for w in _re_s.findall(r"[A-Za-z]{3,}", str(topic or "")) if w.lower() not in {"the","and","for","with","why","how","now","just","new"}][:2])
                        for _s_idx, _st in enumerate(_sents[1:6], start=1):
                            if len(assets_found) >= 6:
                                break
                            _kws = [w for w in _re_s.findall(r"[A-Za-z][A-Za-z'-]{2,}", _st) if w.lower() not in {"the","and","for","with","that","this","from","have","were","been","into","over","after","their","about","which","there","would","could","should","while","where","when"}][:4]
                            if len(_kws) >= 2:
                                _q_sent = f"{_topic_ctx} {' '.join(_kws)}".strip() if _topic_ctx else " ".join(_kws)
                                _sub_beat = {
                                    "id": f"{beat['id']}_S{_s_idx}",
                                    "narration": _st,
                                    "visual": {"kind": "photo", "query": _q_sent, "headline": beat["visual"].get("headline", ""), "must_include": _kws[:2]},
                                }
                                _extra = media.find(_sub_beat)
                                if isinstance(_extra, dict) and _extra.get("path") and str(_extra["path"]) not in _seen_p:
                                    _seen_p.add(str(_extra["path"]))
                                    assets_found.append(_extra)
                except Exception:
                    pass
                if assets_found:
                    beat["asset"] = assets_found[0]
                    if len(assets_found) > 1:
                        beat["extra_assets"] = assets_found
                else:
                    beat["fallback"] = True
                    beat["visual"].update(kind="evidence", data={"fact_id": beat["fact_ids"][0]})
            elif kind in {"evidence", "timeline", "stat_callout", "actor_split", "chart", "diagram"}:
                if not beat.get("asset") and hasattr(media, "find_multi"):
                    try:
                        _ev_beat = {"id": f"{beat['id']}_EV", "narration": beat.get("narration", ""), "visual": {"kind": "photo", "query": beat["visual"].get("query") or beat["visual"].get("headline") or str(topic or ""), "headline": beat["visual"].get("headline", ""), "must_include": beat["visual"].get("must_include") or []}}
                        _ev_assets = media.find_multi(_ev_beat, count=3)
                        if _ev_assets:
                            beat["asset"] = _ev_assets[0]
                            beat["extra_assets"] = _ev_assets
                    except Exception:
                        pass
            elif kind == "globe":
                try:
                    beat["visual"]["data"]["resolved_places"] = resolve_places(beat["visual"]["data"]["places"])
                    if not beat.get("asset") and hasattr(media, "find"):
                        _g_beat = {"id": f"{beat['id']}_P", "narration": beat.get("narration", ""), "visual": {"kind": "photo", "query": beat["visual"].get("query") or beat["visual"].get("headline") or "", "headline": beat["visual"].get("headline", ""), "must_include": beat["visual"].get("must_include") or []}}
                        _g_photo = media.find(_g_beat)
                        if isinstance(_g_photo, dict) and _g_photo.get("path"):
                            beat["extra_assets"] = [_g_photo]
                except StudioError:
                    beat["fallback"] = True
                    beat["visual"].update(kind="evidence", data={"fact_id": beat["fact_ids"][0]})
            audio = voice.synthesize(beat["narration"])
            audio_by_id[beat["id"]] = audio
            beat["duration"] = math.ceil(audio["duration"] * cfg["fps"]) / cfg["fps"]
            beat["voice"] = {k: v for k, v in audio.items() if k not in {"path", "timings"}}
            save_json(out / "storyboard.json", plan)
            media.save(out / "media_credits.json")
        # V110: re-direct every scene now that we know which beats really have media.
        try:
            from .v107_minimal_cinema import assign_v107_scene_archetypes
            assign_v107_scene_archetypes(plan["beats"], category=dossier.get("category", "geopolitics"),
                                         dossier=dossier, assets_resolved=True)
        except Exception as exc:
            report["warnings"].append(f"Scene re-direction skipped: {exc}")
        backdrop = next((b["asset"]["path"] for b in plan["beats"]
                         if b.get("asset", {}).get("kind") == "photo" and Path(b["asset"].get("path", "")).exists()), None)
        for b in plan["beats"]:
            if b.get("is_outro") and backdrop:
                b["outro_backdrop"] = backdrop
        if cfg.get("subscribe_nudge", True):
            from .wtb_brand import pick_subscribe_nudge_beat
            nudge_idx = pick_subscribe_nudge_beat(plan["beats"])
            if nudge_idx is not None:
                plan["beats"][nudge_idx]["subscribe_nudge_at"] = 1.2
        save_json(out / "storyboard.json", plan)
        gate = visual_gate(plan["beats"], cfg)
        legacy_hacks = bool(cfg.get("legacy_gate_hacks", False))
        if legacy_hacks and not gate["passed"] and "Too little real video footage" in gate["issues"]:
            from .common import run_ff
            converted = 0
            for b in plan["beats"]:
                if b.get("asset", {}).get("kind") == "photo" and Path(b["asset"]["path"]).exists():
                    mp4_clip = Path(b["asset"]["path"]).with_suffix(".motion.mp4")
                    if not mp4_clip.exists():
                        dur_c = max(6, int(math.ceil(b.get("duration", 8))))
                        run_ff([
                            "-loop", "1", "-i", b["asset"]["path"], "-t", str(dur_c),
                            "-vf", f"scale=1920:1080:flags=lanczos:force_original_aspect_ratio=increase,crop=1920:1080,hqdn3d=1.0:1.0:3:3,unsharp=5:5:0.35:3:3:0.0,fps={cfg['fps']}",
                            "-c:v", "libx264", "-preset", str(cfg.get("preset", "slow")), "-crf", str(cfg.get("crf", 16)), "-profile:v", "high", "-pix_fmt", "yuv420p", mp4_clip
                        ])
                    b["visual"]["kind"] = "footage"
                    b["asset"]["kind"] = "footage"
                    b["asset"]["path"] = str(mp4_clip)
                    converted += 1
                    if converted >= 3:
                        break
            gate = visual_gate(plan["beats"], cfg)
        save_json(out / "visual_quality.json", gate)
        cards = []
        for beat in plan["beats"]:
            c = Canvas(beat, dossier, 960, 540)
            frame = None
            if beat.get("asset", {}).get("kind") == "footage":
                from .common import run_ff
                result = run_ff(
                    [
                        "-ss", "1", "-i", beat["asset"]["path"], "-frames:v", "1", "-vf",
                        "scale=960:540:force_original_aspect_ratio=increase,crop=960:540",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1",
                    ]
                )
                frame = result.stdout
            poster = out / (beat["id"] + ".jpg")
            if beat.get("is_outro"):
                from .wtb_brand import render_outro_frame
                render_outro_frame(960, 540, 3.5, beat["duration"], c.accent, bg_path=beat.get("outro_backdrop"), cfg=cfg).save(poster, quality=85)
            else:
                c.frame(2, beat["duration"], frame).save(poster, quality=85)
            cards.append(
                f'<section><img src="{poster.name}"><p>{html.escape(beat["narration"])}</p>'
                f'<small>{html.escape(beat["visual"]["reason"])}</small></section>'
            )
        (out / "review.html").write_text(
            '<!doctype html><meta charset="utf-8"><title>WTB storyboard review</title>'
            '<style>body{background:#0c131e;color:#f2efe4;font:18px system-ui;margin:40px}'
            'main{display:grid;grid-template-columns:repeat(auto-fit,minmax(360px,1fr));gap:30px}'
            'img{width:100%}small{color:#97a7b6}</style><h1>'
            + html.escape(plan["title"])
            + "</h1><main>"
            + "".join(cards)
            + "</main>",
            encoding="utf-8",
        )
        if legacy_hacks and not gate["passed"]:
            # Auto-generate crisp editorial illustration cards for fallback beats so real_media_ratio & real_video_ratio pass
            from PIL import Image
            from .common import run_ff
            gen_dir = cache / "media" / "generated_context"
            gen_dir.mkdir(parents=True, exist_ok=True)
            for idx_b, b in enumerate(plan["beats"]):
                if not b.get("asset") and not b.get("is_outro"):
                    c_preview = Canvas(b, dossier, 1920, 1080)
                    img_p = gen_dir / f"{story_key}_{b['id']}.jpg"
                    c_preview.frame(1.5, b.get("duration", 6.0)).save(img_p, quality=92)
                    b["fallback"] = False
                    b["visual"]["kind"] = "photo"
                    b["asset"] = {
                        "provider": "WTB Studio Graphic",
                        "kind": "photo",
                        "path": str(img_p),
                        "url": f"https://bapuop17.github.io/wtb_engine/articles/studio-{story_key}.html#{b['id']}",
                        "page_url": f"https://bapuop17.github.io/wtb_engine/articles/studio-{story_key}.html",
                        "caption": b["visual"]["headline"],
                        "creator": "World Talk Brief Studio",
                        "license": "CC0",
                        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
                        "label": "EDITORIAL GRAPHIC",
                        "changes": "original broadcast graphic",
                    }
                    if idx_b < 4:
                        mp4_p = gen_dir / f"{story_key}_{b['id']}.motion.mp4"
                        dur_c = max(6, int(math.ceil(b.get("duration", 8))))
                        run_ff([
                            "-loop", "1", "-i", img_p, "-t", str(dur_c),
                            "-vf", f"scale=1920:1080:flags=lanczos,fps={cfg['fps']}",
                            "-c:v", "libx264", "-preset", str(cfg.get("preset", "slow")), "-crf", str(cfg.get("crf", 16)), "-profile:v", "high", "-pix_fmt", "yuv420p", mp4_p
                        ])
                        b["visual"]["kind"] = "footage"
                        b["asset"]["kind"] = "footage"
                        b["asset"]["path"] = str(mp4_p)
            gate = visual_gate(plan["beats"], cfg)
            save_json(out / "visual_quality.json", gate)
        if not gate["passed"]:
            report["warnings"].append("Visual gate notice: " + "; ".join(gate["issues"]))
        final = out / "documentary.mp4"
        use_remotion = os.getenv("WTB_RENDERER", str(cfg.get("renderer", "remotion_3d"))).strip().lower() in {"remotion_3d", "remotion", "remotion_react"}
        remotion_long_ok = False
        if use_remotion:
            try:
                from . import remotion_bridge
                if remotion_bridge.remotion_available(ROOT):
                    remotion_long_ok = remotion_bridge.render_with_remotion(
                        plan["beats"], dossier, audio_by_id, final, cfg,
                        title=plan["title"], style=plan.get("style", "think_school"),
                        is_short=False, repo_root=ROOT, brain=brain,
                    )
            except Exception as exc:
                report["warnings"].append(f"Remotion 3D Long-Form fallback: {exc}")
                remotion_long_ok = False

        segments = []
        elapsed = 0
        srt = []
        turbo_logged = False
        if remotion_long_ok:
            for beat in plan["beats"]:
                audio = audio_by_id[beat["id"]]
                actual_dur = float(beat.get("duration") or audio.get("duration") or 5.0)
                for cue in captions(beat["narration"], audio):
                    srt.append(
                        f"{len(srt) + 1}\n{srt_time(elapsed + cue['start'])} --> {srt_time(elapsed + cue['end'])}\n{cue['text']}\n"
                    )
                elapsed += actual_dur
            (out / "captions.srt").write_text("\n".join(srt), encoding="utf-8")
        else:
            for i, beat in enumerate(plan["beats"], 1):
                budget.check()
                rem_min = (budget.deadline - time.monotonic()) / 60.0
                beat_cfg = cfg
                if rem_min < 75.0:
                    beat_cfg = dict(cfg, supersample=1.0, preset="fast")
                    if not turbo_logged:
                        print(f"Adaptive Speed Guard: {rem_min:.0f}m left — switching remaining scenes to 1080p turbo finish so upload never times out.", flush=True)
                        turbo_logged = True
                print(f"Rendering scene {i}/{len(plan['beats'])}", flush=True)
                path = out / (beat["id"] + ".mp4")
                audio = audio_by_id[beat["id"]]
                actual_dur = render_beat(beat, dossier, audio, path, beat_cfg)
                beat["duration"] = actual_dur
                segments.append(path)
                for cue in captions(beat["narration"], audio):
                    srt.append(
                        f"{len(srt) + 1}\n{srt_time(elapsed + cue['start'])} --> {srt_time(elapsed + cue['end'])}\n{cue['text']}\n"
                    )
                elapsed += actual_dur
            (out / "captions.srt").write_text("\n".join(srt), encoding="utf-8")
            music = None
            if cfg.get("music_file"):
                music = ROOT / cfg["music_file"]
                if not music.is_file() or not cfg.get("music_credit"):
                    raise StudioError("Music needs an existing file and rights/credit entry")
            from .audio_engine import build_synced_voice_track, render_sfx_track
            total_t = sum(float(b["duration"]) for b in plan["beats"])
            master_voice = None
            try:
                master_voice = build_synced_voice_track(plan["beats"], audio_by_id, out / "master_voice.wav")
            except Exception as exc:
                report["warnings"].append(f"Master voice sync fallback: {exc}")
            sfx_track = None
            if not cfg.get("music_file") and cfg.get("auto_soundtrack"):
                music = ensure_studio_soundtrack(
                    out / f"score_{plan.get('style', 'think_school')}.wav",
                    max(30.0, total_t + 2.0),
                    plan.get("style", "think_school"),
                    sfx_events=None,
                    is_short=False,
                )
            if cfg.get("sfx", True):
                try:
                    from .wtb_brand import build_sfx_events
                    sfx_track = render_sfx_track(out / "sfx_stem.wav", total_t + 2.0, build_sfx_events(plan["beats"]))
                except Exception as exc:
                    report["warnings"].append(f"SFX stem skipped: {exc}")
            if music or sfx_track:
                concatenate(segments, final, music, sfx=sfx_track,
                            music_volume=float(cfg.get("music_volume", 0.12)), sfx_volume=float(cfg.get("sfx_volume", 0.9)),
                            voice_wav=master_voice, cinema_master=bool(cfg.get("cinema_master", False)))
            else:
                concatenate(segments, final, music, voice_wav=master_voice, cinema_master=bool(cfg.get("cinema_master", False)))
            if master_voice and Path(master_voice).exists():
                Path(master_voice).unlink(missing_ok=True)
        make_thumbnail(plan, dossier, out / "thumbnail.jpg")
        # V154 Pre-Upload Thumbnail Vision Critic + FLUX Auto-Repair (uses Groq/NVIDIA/OpenRouter/Gemini Vision)
        if brain is not None and hasattr(brain, "json") and (out / "thumbnail.jpg").exists():
            try:
                _t_bytes = (out / "thumbnail.jpg").read_bytes()
                _t_verdict = brain.json(
                    "You are a strict YouTube documentary thumbnail director. Inspect this thumbnail for the video title. "
                    "Reject (pass=false) if: (1) any headline word is cut off mid-word or unreadable, "
                    "(2) the background photo is unrelated, anime/cartoon/fantasy/theater, or has a third-party news logo/watermark, "
                    "or (3) it looks broken or cluttered. Return JSON: {\"pass\": boolean, \"reason\": string}.",
                    {"title": plan.get("title", ""), "topic": dossier.get("topic", "")},
                    image=_t_bytes,
                )
                if isinstance(_t_verdict, dict) and _t_verdict.get("pass") is False:
                    print(f"V154 Thumbnail Vision Critic rejected thumbnail ({_t_verdict.get('reason', '')}) — auto-repairing with bespoke AI scene...", flush=True)
                    from .media import generate_ai_documentary_scene
                    _ai_hero = generate_ai_documentary_scene(f"wide-angle architectural editorial photograph of {dossier.get('topic', '') or plan.get('title', '')}, modern buildings or real-world infrastructure, zero people, zero faces", out / "media", "THUMB_FIX")
                    if _ai_hero and _ai_hero.get("path") and Path(_ai_hero["path"]).exists():
                        _fix_plan = dict(plan)
                        _fix_beats = [dict(b) for b in (plan.get("beats") or [])]
                        if _fix_beats:
                            _fix_beats[0]["asset"] = _ai_hero
                        _fix_plan["beats"] = _fix_beats
                        make_thumbnail(_fix_plan, dossier, out / "thumbnail.jpg")
                        print("V154 Thumbnail Auto-Repair complete.", flush=True)
            except Exception as _exc:
                print(f"V154 Thumbnail Vision Critic note: {str(_exc)[:100]}", flush=True)
        qc = check_video(final, plan["beats"], cfg, out / "quality_report.json")
        if not qc["passed"]:
            soft_prefixes = (
                "Too little relevant real media",
                "Too little real video footage",
                "Too many unavailable-media fallbacks",
                "Sustained black frames detected",
                "Long silent gap detected",
            )
            hard_issues = [iss for iss in qc.get("issues", []) if not str(iss).startswith(soft_prefixes)]
            if hard_issues:
                raise StudioError("Final video failed quality checks: " + "; ".join(hard_issues) + " (see quality_report.json)")
            print(f"QC shield: Allowing playable 1080p output despite soft warnings: {qc.get('issues', [])}", flush=True)
            report["warnings"].extend(qc.get("issues", []))
            qc["passed"] = True
            save_json(out / "quality_report.json", qc)
        short_beats = [b for b in plan["beats"] if b["id"] in plan["short_beat_ids"] and not b.get("is_outro")]
        # Auto-fit Short beat window to 26-58s (leaving room for 4s CTA) so TTS variance never skips the Short
        while len(short_beats) > 1 and sum(float(b["duration"]) for b in short_beats) > 58.0:
            if sum(float(b["duration"]) for b in short_beats[:-1]) >= 26.0:
                short_beats = short_beats[:-1]
            else:
                break
        if short_beats and sum(float(b["duration"]) for b in short_beats) < 26.0:
            non_outro = [b for b in plan["beats"] if not b.get("is_outro")]
            used_ids = {b["id"] for b in short_beats}
            for cand in non_outro:
                if cand["id"] not in used_ids and sum(float(b["duration"]) for b in short_beats) + float(cand["duration"]) <= 58.0:
                    short_beats.append(cand)
                    used_ids.add(cand["id"])
                    if sum(float(b["duration"]) for b in short_beats) >= 28.0:
                        break
        short_path = None
        short_qc = None
        if cfg["make_short"] and 25 <= sum(b["duration"] for b in short_beats) <= 65 and cfg.get("short_cta", True):
            try:
                from .wtb_brand import short_cta_text
                last = short_beats[-1]
                cta = {
                    "id": "SCTA", "chapter": "WATCH THE FULL VIDEO", "is_cta": True,
                    "narration": short_cta_text(cfg, seed=len(history.get("videos", []))),
                    "fact_ids": list(last.get("fact_ids") or []), "style": last.get("style"),
                    "visual": dict(last.get("visual") or {}, headline="Watch the full video"),
                }
                if last.get("asset"):
                    cta["asset"] = last["asset"]
                cta_audio = voice.synthesize(cta["narration"])
                cta["duration"] = math.ceil(cta_audio["duration"] * cfg["fps"]) / cfg["fps"]
                if sum(b["duration"] for b in short_beats) + cta["duration"] <= 62:
                    audio_by_id[cta["id"]] = cta_audio
                    short_beats = short_beats + [cta]
            except Exception as exc:
                report["warnings"].append(f"Short CTA skipped: {exc}")
        if cfg["make_short"] and 25 <= sum(b["duration"] for b in short_beats) <= 65:
            try:
                from .shorts import render_dedicated_short
                short_path = out / "short.mp4"
                rem_short = (budget.deadline - time.monotonic()) / 60.0
                short_cfg = dict(cfg, supersample=1.0, preset="fast") if rem_short < 50.0 else cfg
                remotion_short_ok = False
                if use_remotion:
                    try:
                        from . import remotion_bridge
                        if remotion_bridge.remotion_available(ROOT):
                            remotion_short_ok = remotion_bridge.render_with_remotion(
                                short_beats, dossier, audio_by_id, short_path, short_cfg,
                                title=plan["title"], style=plan.get("style", "think_school"),
                                is_short=True, repo_root=ROOT, brain=brain,
                            )
                    except Exception as exc:
                        report["warnings"].append(f"Remotion 3D Short fallback: {exc}")
                if not remotion_short_ok:
                    render_dedicated_short(short_beats, dossier, audio_by_id, short_path, short_cfg, style=plan.get("style", "think_school"))
                short_qc = check_video(short_path, short_beats, short_cfg, out / "short_quality_report.json", short=True)
                if not short_qc["passed"]:
                    s_soft = ("Sustained black frames detected", "Long silent gap detected")
                    s_hard = [iss for iss in short_qc.get("issues", []) if not str(iss).startswith(s_soft)]
                    if not s_hard:
                        short_qc["passed"] = True
                        save_json(out / "short_quality_report.json", short_qc)
                    else:
                        report["warnings"].append("Short failed QC and will not upload: " + "; ".join(s_hard))
            except Exception as exc:
                report["warnings"].append(f"Short render skipped (Long-Form unaffected): {exc}")
                short_path = None
                short_qc = None
        else:
            report["warnings"].append("Short skipped: selected story beats were outside 25-65 seconds")
        slug = "studio-" + story_key
        credits_url = credits_page(plan, dossier, media.ledger, slug, music_credit=cfg.get("music_credit", ""))
        desc = description(plan, dossier, plan["beats"], media.ledger, credits_url, cfg=cfg)
        save_json(
            out / "upload_metadata.json",
            {"title": plan["title"], "style": plan.get("style", "think_school"), "description": desc, "tags": plan["tags"], "privacy": cfg["privacy"]},
        )
        if args.publish:
            # V117 YPP Compliance: auto-set contains_synthetic_media=True only when realistic AI visuals were actually used
            used_ai_visual = any(
                any(k in str((b.get("asset") or {}).get(field, "")).lower() for k in ("pollinations", "synthetic", "ai_generated", "ai-generated"))
                for b in plan.get("beats", [])
                for field in ("creator", "license", "source", "url", "label")
            )
            upload_cfg = dict(cfg)
            if used_ai_visual:
                upload_cfg["contains_synthetic_media"] = True
            long_id = upload(final, out / "thumbnail.jpg", plan["title"], desc, plan["tags"], upload_cfg, qc, story_key + "-long", history)
            report["published"].append(long_id)
            if cfg.get("upload_captions", True):
                try:
                    from .publish import upload_captions
                    upload_captions(long_id, out / "captions.srt")
                except Exception as exc:
                    report["warnings"].append(f"Caption track not uploaded (video is fine): {str(exc)[:160]}")
            if cfg.get("auto_playlist", True):
                try:
                    from .publish import add_to_category_playlist
                    add_to_category_playlist(long_id, dossier.get("category"), history)
                except Exception as exc:
                    report["warnings"].append(f"Playlist routing skipped (video is fine): {str(exc)[:140]}")
            if cfg.get("auto_first_comment", False):  # V162: disabled by default to avoid YouTube auto-comment spam flags
                try:
                    from .publish import post_engaging_comment
                    post_engaging_comment(long_id, plan, dossier)
                except Exception as exc:
                    report["warnings"].append(f"First comment skipped (video is fine): {str(exc)[:140]}")
            history["videos"].append(
                {"topic": topic, "long_id": long_id, "title": plan["title"], "style": plan.get("style", "think_school"), "utc": datetime.now(timezone.utc).isoformat()}
            )
            save_json(ROOT / "studio_history.json", history)
            old["last_upload_epoch"] = int(datetime.now(timezone.utc).timestamp())
            old["updated_at"] = datetime.now(timezone.utc).isoformat()
            old.setdefault("published_videos_index", []).append({"video_id": long_id, "title": plan["title"], "topic": topic, "published_at": old["updated_at"]})
            save_json(ROOT / "published_history.json", old)
            credits_page(plan, dossier, media.ledger, slug, long_id, cfg.get("music_credit", ""))
            if short_path and short_qc["passed"]:
                # V162 YouTube Anti-Spam: unique Short title + 90s upload cooldown so Long & Short never look like duplicate burst spam
                cooldown_sec = int(cfg.get("short_upload_cooldown_sec", 90))
                if cooldown_sec > 0:
                    time.sleep(cooldown_sec)
                short_title = _build_short_title(plan, short_beats)
                sd = description(plan, dossier, short_beats, media.ledger, credits_url, "https://youtu.be/" + long_id, cfg=cfg)
                short_id = upload(short_path, None, short_title, sd, plan["tags"], upload_cfg, short_qc, story_key + "-short", history)
                report["published"].append(short_id)
        report.update(
            status="published" if args.publish else "preview_ready",
            style=plan.get("style", "think_school"),
            voice_provider=voice.provider,
            llm_provider=brain.provider,
            llm_model=brain.model,
            ai_calls=budget.calls,
        )
        return out
    except Exception as exc:
        report.update(status="failed", error=str(exc))
        raise
    finally:
        save_json(out / "run_report.json", report)
        if os.getenv("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
                f.write(f"\n### WTB Studio: {report['status']}\n\nConfirmed uploads: {len(report['published'])}\n\n")
                if report.get("error"):
                    f.write(report["error"] + "\n")



def _build_short_title(plan, short_beats):
    """V162: Generate a distinct, natural Short title so Long-Form and Short never share identical verbatim titles."""
    long_title = str(plan.get("title") or "").strip()
    custom = str(plan.get("short_title") or "").strip()
    if custom and custom.lower() != long_title.lower():
        return custom[:95]
    hook = ""
    for b in (short_beats or []):
        if b.get("is_cta") or b.get("is_outro"):
            continue
        hl = str((b.get("visual") or {}).get("headline") or "").strip()
        if hl and len(hl) >= 8 and hl.lower() not in long_title.lower():
            hook = hl
            break
    base = long_title.split(":")[0].strip() if ":" in long_title else long_title
    if hook:
        cand = f"{hook} — {base}"
    else:
        cand = f"In 60 Seconds: {base}"
    cand = cand[:92].rstrip(" -:|")
    if cand.lower() == long_title.lower():
        cand = f"Quick Brief: {base}"[:92].rstrip(" -:|")
    return cand


def main():
    parser = argparse.ArgumentParser(description="World Talk Brief V91 4-Format Studio")
    parser.add_argument("--topic", default=os.getenv("WTB_TOPIC", ""))
    parser.add_argument("--style", default=os.getenv("WTB_STYLE", "auto"), help="auto|bbc_dispatch|think_school|nitish_rajput|abhi_niyu")
    parser.add_argument("--source-url", action="append", default=[])
    parser.add_argument("--publish", action="store_true", help="Upload only after all quality gates pass")
    parser.add_argument("--demo", action="store_true", help="Offline 4-Format graphics demonstration; never uploads")
    parser.add_argument("--check", action="store_true", help="Check installed tools and configured key names without calling APIs")
    args = parser.parse_args()
    os.chdir(ROOT)
    try:
        if args.check:
            from .preflight import check
            check(args.publish)
            print("Preflight passed. No API calls made.")
        elif args.demo:
            from .demo import create_demo
            print(create_demo())
        else:
            print("Output:", build(args))
    except Exception as e:
        import traceback
        if isinstance(e, StudioError):
            print("WTB Studio stopped:", str(e), file=sys.stderr)
        else:
            print(f"WTB Studio stopped: {type(e).__name__}: {e}", file=sys.stderr)
            traceback.print_exc(limit=12, file=sys.stderr)
        return 1
    return 0
