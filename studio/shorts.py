"""V94 Dedicated Retention-Engineered YouTube Shorts Production Workflow (1080x1920, 9:16)."""
import math
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageOps
from .common import ffmpeg, save_json
from .audio_engine import build_synced_voice_track, generate_documentary_score, master_video_with_sound_design, render_sfx_track
from . import wtb_brand
from .render import Canvas, ease, font, wrap, text_block, WHITE, STYLE_THEMES
from . import v120_geonews_map_cinema as v120


SHORTS_DIRECTOR_PROMPT = """Write a high-retention 38-to-48 second YouTube Short (105-135 words) for World Talk Brief.
CRITICAL SHORTS RULES (2026-2027 Retention Standard):
- Beat S01 (0-3s HOOK): Start with a shocking concrete number, paradox, or immediate visual stakes — ZERO greetings or slow intros!
- Beats S02-S06 (3-40s): Fast-paced escalating story beats (16-24 words each, ~5-7s per beat with 2 visual cuts each = visual change every 2.8 seconds!).
- Beat S07 (last 4s PAYOFF/CTA): Sharp unforgettable twist or punchline + natural 4-word CTA ("Follow for daily breakdowns.").
- Visual kinds: 'photo', 'footage', 'globe', 'stat_callout', 'actor_split'.
- Return JSON: {"title":"punchy under-75-char title #Shorts","hook_banner":"2-4 CAPS WORDS","beats":[{"id":"S01","chapter":"HOOK","narration":"...","fact_ids":["F1"],"visual":{"kind":"photo","headline":"3-5 words","query":"specific vertical-friendly visual query","must_include":["entity"],"reason":"why","data":{}}}]}
"""


def draw_shorts_word_highlight_captions(im, cues, t, accent_color=(250, 204, 21)):
    """Draws 2026-2027 retention-style active word-by-word highlighted vertical captions in the safe center-lower zone."""
    cue = next((c for c in cues if c["start"] <= t <= c["end"] + 0.06), None)
    if not cue:
        return im
    w, h = im.size
    s = w / 1080.0
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = font(int(54 * s), True)
    words = str(cue["text"]).upper().split()
    if not words:
        return im

    # Determine which word is actively spoken right now (real word timings when the voice provider gave them)
    timed = cue.get("words") or []
    if timed and len(timed) == len(words):
        active_idx = 0
        for i_w, tw in enumerate(timed):
            if float(tw.get("start", 0.0)) <= t:
                active_idx = i_w
    else:
        dur = max(0.15, cue["end"] - cue["start"])
        prog = max(0.0, min(0.999, (t - cue["start"]) / dur))
        active_idx = min(len(words) - 1, int(prog * len(words)))

    # Group into 1 or 2 crisp lines (max 3-4 words per line for huge readable Shorts impact)
    lines = []
    cur = []
    cur_w = 0
    max_w = w * 0.84
    space_w = d.textlength(" ", font=f)
    for idx, wd in enumerate(words):
        ww = d.textlength(wd, font=f)
        if cur and cur_w + space_w + ww > max_w:
            lines.append(cur)
            cur = [(idx, wd, ww)]
            cur_w = ww
        else:
            cur.append((idx, wd, ww))
            cur_w += (space_w if len(cur) > 1 else 0) + ww
    if cur:
        lines.append(cur)

    line_h = int(72 * s)
    total_h = len(lines) * line_h
    y = int(h * 0.74 - total_h / 2)

    for line in lines:
        lw = sum(item[2] for item in line) + space_w * max(0, len(line) - 1)
        x = (w - lw) / 2.0
        for idx, wd, ww in line:
            is_active = (idx == active_idx)
            if is_active:
                pad_x, pad_y = int(14 * s), int(6 * s)
                d.rounded_rectangle(
                    (x - pad_x, y - pad_y, x + ww + pad_x, y + int(56 * s) + pad_y),
                    radius=int(12 * s),
                    fill=(*accent_color, 245),
                )
                d.text((x, y), wd, font=f, fill=(10, 14, 22, 255))
            else:
                # Heavy black stroke/shadow for ultra-clean legibility over bright footage
                for ox, oy in [(-3, -3), (3, -3), (-3, 3), (3, 3), (0, 5)]:
                    d.text((x + ox, y + oy), wd, font=f, fill=(0, 0, 0, 235))
                d.text((x, y), wd, font=f, fill=(255, 255, 255, 255))
            x += ww + space_w
        y += line_h
    return Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB")


def render_dedicated_short(short_beats, dossier, audio_by_id, out_mp4, cfg, style="think_school"):
    """
    Renders a native 1080x1920 9:16 YouTube Short with:
    - Fast 2.8-second multi-shot visual cuts + Whip-Pan/Zoom-Flash transitions
    - Top hook banner & smooth retention progress bar
    - Word-by-word active highlighted captions
    - Dedicated 120 BPM Shorts musical score + cut whoosh/impact SFX mastered to -14 LUFS
    """
    w, h, fps = 1080, 1920, int(cfg.get("fps", 24))
    out_mp4 = Path(out_mp4)
    raw_mp4 = out_mp4.with_suffix(".raw.mp4")
    voice_concat = out_mp4.with_suffix(".voice.wav")
    score_wav = out_mp4.with_suffix(".score.wav")

    # V111.1 Sample-exact voice concatenation locked to exact beat durations (zero A/V or caption drift)
    v_list = None
    for b in short_beats:
        b["duration"] = max(1, int(round(float(b["duration"]) * fps))) / float(fps)
    build_synced_voice_track(short_beats, audio_by_id, voice_concat)

    total_dur = sum(float(b["duration"]) for b in short_beats)
    sfx_events = [{"time": 0.05, "kind": "impact_boom", "gain": 0.85}]
    elapsed = 0.0

    encoder = subprocess.Popen(
        [
            ffmpeg(), "-y", "-v", "error", "-nostdin",
            "-f", "rawvideo", "-vcodec", "rawvideo", "-s", f"{w}x{h}", "-r", str(fps), "-pix_fmt", "rgb24", "-i", "-",
            "-c:v", "libx264", "-preset", cfg.get("preset", "medium"), "-crf", str(cfg.get("crf", 15)), "-profile:v", "high", "-level", "4.2", "-tune", "film", "-pix_fmt", "yuv420p",
            str(raw_mp4),
        ],
        stdin=subprocess.PIPE,
    )

    theme = STYLE_THEMES.get(style, STYLE_THEMES["think_school"])
    accent = theme["accent"]

    use_geonews = str(cfg.get("shorts_theme", "v120_geonews")).lower() != "classic"
    try:
        for b_idx, beat in enumerate(short_beats):
            dur = float(beat["duration"])
            nframes = max(1, int(round(dur * fps)))
            if b_idx > 0:
                _s_kind = "camera_click" if (beat.get("asset") or {}).get("kind") == "photo" else "whoosh"
                sfx_events.append({"time": elapsed, "kind": _s_kind, "gain": 0.68})
            if beat["visual"]["kind"] in {"stat_callout", "chart"}:
                sfx_events.append({"time": elapsed + 0.35, "kind": "data_tick", "gain": 0.80})
            if beat["visual"]["kind"] == "evidence":
                sfx_events.append({"time": elapsed + 0.35, "kind": "highlighter", "gain": 0.80})

            canvas = Canvas(beat, dossier, w, h)
            cues = wtb_brand.caption_cues_for_shorts(beat["narration"], audio_by_id.get(beat["id"]) or {"duration": dur}, dur, max_words=3)

            # V103: Decode real HD footage MP4 clips natively in 9:16 Shorts (no more beige cards replacing video!)
            decoder = None
            frame_bytes = w * h * 3
            asset = beat.get("asset") or {}
            if asset.get("kind") == "footage" and asset.get("path") and Path(asset["path"]).exists():
                decoder = subprocess.Popen(
                    [
                        ffmpeg(), "-v", "error", "-nostdin", "-stream_loop", "-1", "-i", str(asset["path"]),
                        "-an", "-vf", f"scale={w}:{h}:flags=lanczos:force_original_aspect_ratio=increase,crop={w}:{h},hqdn3d=1.0:1.0:3:3,unsharp=5:5:0.35:3:3:0.0,fps={fps}",
                        "-t", str(dur + 0.5), "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1",
                    ],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                )

            # V111: Preload all beat photos for fast 2.5s vertical multi-shot cuts with face-aware crop & whip-pan FX
            from .v107_minimal_cinema import apply_cinema_cut_fx, grade_live_backdrop, load_cover_image
            short_stills = []
            if decoder is None and beat["visual"].get("kind") in {"photo", "footage"}:
                p_paths = []
                if asset.get("kind") == "photo" and asset.get("path") and Path(asset["path"]).exists():
                    p_paths.append(asset["path"])
                for ea in beat.get("extra_assets") or []:
                    ep = ea.get("path") if isinstance(ea, dict) else None
                    if ea and ea.get("kind") == "photo" and ep and Path(ep).exists() and ep not in p_paths:
                        p_paths.append(ep)
                for pp in p_paths[:4]:
                    try:
                        short_stills.append(load_cover_image(pp, w, h, overscan=1.12))
                    except Exception:
                        pass
            if len(short_stills) < 2:
                # Top up with distinct unused photos from other beats in this Short so no single face stays frozen across beats!
                _cur_paths = {str((a or {}).get("path") or "") for a in ([beat.get("asset")] + list(beat.get("extra_assets") or [])) if isinstance(a, dict)}
                for _ob_i, _ob in enumerate(short_beats):
                    if _ob_i == b_idx or len(short_stills) >= 3:
                        continue
                    for _oa in ([_ob.get("asset")] + list(_ob.get("extra_assets") or [])):
                        if not isinstance(_oa, dict) or _oa.get("kind") != "photo":
                            continue
                        _op = str(_oa.get("path") or "")
                        if _op and _op not in _cur_paths and Path(_op).exists():
                            try:
                                short_stills.append(load_cover_image(_op, w, h, overscan=1.12))
                                _cur_paths.add(_op)
                                if len(short_stills) >= 3:
                                    break
                            except Exception:
                                pass

            # V121 Dynamic Per-Sentence Multi-Topic 3D Visual Router (ZERO stuck frames, ZERO mismatched visuals!)
            beat_text = " ".join([
                str(beat.get("narration") or ""),
                str(beat.get("visual", {}).get("headline") or ""),
                str(beat.get("visual", {}).get("query") or ""),
            ])
            vis_segs = v120.split_beat_into_visual_segments(
                beat.get("narration") or beat.get("visual", {}).get("headline") or "",
                duration=dur,
                existing_places=beat.get("visual", {}).get("data", {}).get("resolved_places"),
                force_kind=str(beat.get("visual", {}).get("kind") or ""),
            )
            sat_caches = [{} for _ in vis_segs]
            raw_facts = (dossier.get("facts") if isinstance(dossier, dict) else None) or []
            facts_map = {f.get("id"): f for f in raw_facts if isinstance(f, dict) and f.get("id")} if isinstance(raw_facts, list) else (raw_facts if isinstance(raw_facts, dict) else {})
            ev_text = " ".join(
                str(e.get("text") or e.get("quote") or "")
                for fid in (beat.get("fact_ids") or [])
                for e in ((facts_map.get(fid) or {}).get("evidence") or [])
                if isinstance(e, dict)
            ) or beat_text
            seg_figs = [wtb_brand.find_verified_figure(sg.get("text") or "", ev_text) for sg in vis_segs]
            # Real-editor per-sentence SFX sync: whoosh on every mid-beat visual switch + data_tick on verified red stat pop-in
            for si, sg in enumerate(vis_segs):
                if si > 0:
                    sfx_events.append({"time": elapsed + float(sg["start"]), "kind": "whoosh", "gain": 0.68})
                if seg_figs[si]:
                    sfx_events.append({"time": elapsed + float(sg["start"]) + 0.35, "kind": "data_tick", "gain": 0.78})
            pip_label = str(beat.get("visual", {}).get("headline") or "WORLD TALK BRIEF").upper()
            ss_factor = float(cfg.get("supersample", 1.0))
            story_title = str((dossier.get("title") if isinstance(dossier, dict) else "") or beat.get("visual", {}).get("headline") or "")
            is_24h_roundup = any(k in (story_title + " " + beat_text).lower() for k in ("24 hours", "last 24", "world roundup", "global briefing", "today in the world"))

            use_mblur = bool(cfg.get("motion_blur", False))
            prev_3d_im = None
            try:
                for f_i in range(nframes):
                    t_local = f_i / float(fps)
                    t_global = elapsed + t_local
                    v_data = None
                    if decoder:
                        raw_f = decoder.stdout.read(frame_bytes)
                        if len(raw_f) == frame_bytes:
                            v_data = raw_f

                    # Pick active sentence segment so visual switches dynamically as each sentence is spoken
                    seg_idx = 0
                    for si, sg in enumerate(vis_segs):
                        if t_local >= sg["start"]:
                            seg_idx = si
                    seg = vis_segs[seg_idx]
                    seg_t = max(0.0, t_local - seg["start"])
                    seg_dur = max(0.5, seg["end"] - seg["start"])
                    seg_mode = seg["mode"]
                    # Current live evidence frame (video clip or cycling HD photos) — computed BEFORE mode balance!
                    ev_im = None
                    if v_data is not None:
                        ev_im = Image.frombytes("RGB", (w, h), v_data)
                    elif short_stills:
                        s_idx = min(len(short_stills) - 1, int(t_local / max(2.0, dur / max(1, len(short_stills)))))
                        ev_im = short_stills[s_idx]

                    # V149 Documentary-First Shorts Rhythm:
                    # Maps ONLY on Beat 0 (opening hook) + Outro CTA! All middle beats show full-screen HD documentary footage/photos or rich editorial data (never repetitive maps or empty radars!)
                    if b_idx > 0 and not beat.get("is_cta"):
                        if ev_im is not None and seg_mode in {"geo_map", "crisis_weather_3d", "health_bio_3d", "space_science_3d", "network_flow_3d", "tech_3d"}:
                            seg_mode = "cinema_media"
                        elif ev_im is None and seg_mode in {"geo_map", "crisis_weather_3d", "health_bio_3d", "space_science_3d"}:
                            seg_mode = "evidence_3d"

                    if use_geonews and beat.get("is_cta"):
                        full_story_geo_txt = f"{(dossier.get('topic') if isinstance(dossier, dict) else '') or ''} {story_title} " + " ".join(str(b.get("narration") or "") for b in short_beats)
                        cta_places = v120.detect_places_from_text(full_story_geo_txt, max_places=2, allow_fallback=True)
                        im = v120.render_3d_globe_frame(w, h, cta_places, t_local, dur=dur, cold_open=True, vehicle="none", supersample=ss_factor)
                        im = v120.draw_globe_cta_overlay(im, t_local, dur=dur)
                    elif use_geonews:
                        # Render the EXACT 3D scene matching what this sentence is talking about
                        if seg_mode == "geo_map":
                            wants_globe = (b_idx == 0 or seg_idx > 0 or len(seg["places"]) >= 2)
                            if wants_globe and seg_t < 0.85:
                                im = v120.render_3d_globe_frame(w, h, seg["places"], seg_t, dur=1.20, cold_open=(b_idx == 0 and is_24h_roundup), vehicle=seg["vehicle"], supersample=ss_factor)
                            elif wants_globe and seg_t < 1.20 and not (b_idx == 0 and is_24h_roundup):
                                # Silky-smooth 0.35s camera zoom-in cross-dissolve from 3D Globe into Regional Flag Map
                                bf = max(0.0, min(1.0, (seg_t - 0.85) / 0.35))
                                g_im = v120.render_3d_globe_frame(w, h, seg["places"], seg_t, dur=1.20, cold_open=False, vehicle=seg["vehicle"], supersample=ss_factor)
                                z = 1.0 + 0.16 * bf
                                cw_z, ch_z = int(w / z), int(h / z)
                                g_im = g_im.crop(((w - cw_z) // 2, (h - ch_z) // 2, (w + cw_z) // 2, (h + ch_z) // 2)).resize((w, h), Image.Resampling.BILINEAR)
                                m_im = v120.render_regional_map_frame(w, h, seg["places"], max(0.0, seg_t - 0.85), dur=max(0.8, seg_dur - 0.85), sat_cache=sat_caches[seg_idx], dashed_arc=seg["dashed"], vehicle=seg["vehicle"], supersample=ss_factor)
                                im = Image.blend(g_im, m_im, bf)
                            elif wants_globe and (b_idx == 0 and is_24h_roundup):
                                im = v120.render_3d_globe_frame(w, h, seg["places"], seg_t, dur=max(1.2, seg_dur), cold_open=True, vehicle=seg["vehicle"], supersample=ss_factor)
                            else:
                                im = v120.render_regional_map_frame(w, h, seg["places"], max(0.0, seg_t - 0.85), dur=max(0.8, seg_dur - 0.85), sat_cache=sat_caches[seg_idx], dashed_arc=seg["dashed"], vehicle=seg["vehicle"], supersample=ss_factor)
                        elif seg_mode == "market_3d":
                            im = v120.render_3d_market_chart_frame(w, h, seg_t, dur=seg_dur, bearish=seg["bearish"], label=pip_label, supersample=ss_factor)
                        elif seg_mode == "tech_3d":
                            im = v120.render_3d_tech_hologram_frame(w, h, seg_t, dur=seg_dur, label=pip_label, supersample=ss_factor)
                        elif seg_mode == "evidence_3d":
                            im = v120.render_3d_evidence_board_frame(w, h, seg_t, dur=seg_dur, headline=pip_label, quote_text=seg["text"], supersample=ss_factor)
                        elif seg_mode == "compare_3d":
                            im = v120.render_3d_compare_frame(w, h, seg_t, dur=seg_dur, headline=pip_label, sentence=seg["text"], supersample=ss_factor)
                        elif seg_mode == "timeline_3d":
                            im = v120.render_3d_timeline_frame(w, h, seg_t, dur=seg_dur, headline=pip_label, sentence=seg["text"], supersample=ss_factor)
                        elif seg_mode == "space_science_3d":
                            im = v120.render_3d_space_science_frame(w, h, seg_t, dur=seg_dur, label=pip_label, supersample=ss_factor)
                        elif seg_mode == "election_poll_3d":
                            im = v120.render_3d_poll_meter_frame(w, h, seg_t, dur=seg_dur, headline=pip_label, sentence=seg["text"], supersample=ss_factor)
                        elif seg_mode == "crisis_weather_3d":
                            im = v120.render_3d_crisis_radar_frame(w, h, seg_t, dur=seg_dur, label=pip_label, supersample=ss_factor)
                        elif seg_mode == "health_bio_3d":
                            im = v120.render_3d_health_bio_frame(w, h, seg_t, dur=seg_dur, label=pip_label, supersample=ss_factor)
                        elif seg_mode == "network_flow_3d":
                            im = v120.render_3d_network_flow_frame(w, h, seg_t, dur=seg_dur, headline=pip_label, sentence=seg["text"], supersample=ss_factor)
                        else:
                            # Full-bleed continuous 60fps Ken-Burns cinema footage/photo when no 3D map/chart/tech is needed
                            if ev_im is not None:
                                s_prog = max(0.0, min(1.0, seg_t / max(0.2, seg_dur)))
                                if short_stills and v_data is None:
                                    s_idx = min(len(short_stills) - 1, seg_idx % len(short_stills))
                                    im = grade_live_backdrop(short_stills[s_idx], w, h, s_prog, is_live_video=False, darken=0.22, vignette=0.45, grain_seed=f_i)
                                else:
                                    im = ev_im if isinstance(ev_im, Image.Image) else Image.fromarray(ev_im)
                            else:
                                im = v120.render_3d_tech_hologram_frame(w, h, seg_t, dur=seg_dur, label=pip_label, supersample=ss_factor)

                        if use_mblur and prev_3d_im is not None and seg_t >= 0.18 and seg_mode in {"geo_map", "tech_3d", "space_science_3d", "market_3d"}:
                            im = Image.blend(im, prev_3d_im, 0.22)
                        prev_3d_im = im
                        if seg_mode not in {"compare_3d", "timeline_3d", "evidence_3d", "election_poll_3d"} and not (b_idx == 0 and seg_idx == 0) and not (ev_im is not None and seg_mode != "cinema_media"):
                            im = v120.draw_editorial_info_overlay(
                                im,
                                headline=pip_label,
                                summary=seg.get("text") or beat.get("narration") or "",
                                kicker="WORLD TALK BRIEF",
                                t=seg_t,
                            )
                        im = v120.apply_cinema_grade(im)

                        # Cold open overlay ONLY on Beat 0 (24h timer for news roundups; topic-specific red-highlight hook otherwise)
                        if b_idx == 0 and seg_idx == 0:
                            im = v120.draw_dynamic_cold_open_overlay(
                                im,
                                headline=str(beat.get("visual", {}).get("headline") or story_title or "WORLD TALK BRIEF"),
                                t=t_local,
                                dur=seg_dur,
                                is_24h_roundup=is_24h_roundup,
                            )

                        # Floating frosted-glass PiP card on 3D backdrop beats when real footage/photo exists
                        if ev_im is not None and seg_mode != "cinema_media" and not (b_idx == 0 and is_24h_roundup):
                            im = v120.draw_glass_pip_card(im, ev_im, label=pip_label, t=seg_t)

                        # Verified giant red impact stat synced to the exact sentence that speaks the figure
                        vfig = seg_figs[seg_idx]
                        if vfig and seg_t >= 0.35 and not (b_idx == 0 and is_24h_roundup):
                            im = v120.draw_red_impact_stat(
                                im,
                                number_str=str(vfig.get("display") or vfig.get("raw") or ""),
                                subtitle=str(vfig.get("label") or beat.get("visual", {}).get("headline") or "")[:34],
                                has_pip=(ev_im is not None and seg_mode != "cinema_media"),
                                t_since_appear=(seg_t - 0.35),
                            )

                        # Crisp whip-zoom transition whenever moving to a new beat OR switching sentence visuals
                        if (seg_t < 0.18 and (b_idx > 0 or seg_idx > 0)):
                            im = apply_cinema_cut_fx(im, seg_t, accent=v120.WTB_RED, dur=0.18)
                    elif short_stills:
                        n_s = max(1, min(len(short_stills), int(dur // 2.5) or 1))
                        shot_d = dur / n_s
                        s_idx = min(n_s - 1, int(t_local / shot_d))
                        s_loc = t_local - s_idx * shot_d
                        s_prog = max(0.0, min(1.0, s_loc / max(0.1, shot_d)))
                        if s_idx % 2 == 1:
                            s_prog = 1.0 - s_prog
                        im = grade_live_backdrop(short_stills[s_idx], w, h, s_prog, is_live_video=False, darken=0.22, vignette=0.48, grain_seed=f_i)
                        if s_loc < 0.20:
                            im = apply_cinema_cut_fx(im, s_loc, accent=accent, dur=0.20)
                    else:
                        im = canvas.frame(t_local, dur, v_data)
                        if v_data is None and beat["visual"].get("kind") == "globe":
                            z = 1.0 + 0.15 * min(1.0, t_local / max(0.5, dur))
                            cw_z, ch_z = int(w / z), int(h / z)
                            im = im.crop(((w - cw_z) // 2, (h - ch_z) // 2, (w + cw_z) // 2, (h + ch_z) // 2)).resize((w, h), Image.Resampling.BILINEAR)
                        if t_local < 0.20 and b_idx > 0:
                            im = apply_cinema_cut_fx(im, t_local, accent=accent, dur=0.20)

                    # Sleek top retention progress bar across full Short duration
                    d = ImageDraw.Draw(im)
                    bar_col = v120.WTB_RED if use_geonews else accent
                    d.rectangle((0, 0, w, 10), fill=(15, 23, 42))
                    d.rectangle((0, 0, int(w * min(1.0, t_global / max(0.1, total_dur))), 10), fill=bar_col)
                    if beat.get("is_cta") and not use_geonews:
                        im = wtb_brand.draw_short_cta(im, t_local, dur, bar_col, cfg)
                    # Captions: top-center white/red kinetic in V120 Geonews mode, else classic lower-center
                    if use_geonews:
                        cap_y = 0.80 if beat.get("is_cta") else 0.77
                        im = v120.draw_kinetic_top_captions(im, cues, t_local, accent_color=v120.WTB_ORANGE, y_ratio=cap_y)
                    elif not use_geonews:
                        im = draw_shorts_word_highlight_captions(im, cues, t_local, accent_color=(250, 204, 21))
                    encoder.stdin.write(im.tobytes())
            finally:
                if decoder:
                    if decoder.poll() is None:
                        decoder.kill()
                    decoder.wait()
                    decoder.stdout.close()
            elapsed += dur
        encoder.stdin.close()
        encoder.wait(timeout=1200)
    finally:
        if encoder.poll() is None:
            encoder.kill()
            encoder.wait()

    sfx_wav = out_mp4.with_suffix(".sfx.wav")
    generate_documentary_score(score_wav, total_dur + 2.0, style=style, sfx_events=None, is_short=True)
    try:
        render_sfx_track(sfx_wav, total_dur + 2.0, sfx_events if cfg.get("sfx", True) else [])
    except Exception:
        sfx_wav = None
    master_video_with_sound_design(raw_mp4, voice_concat, score_wav, out_mp4, is_short=True, sfx_wav=sfx_wav,
                                   sfx_volume=float(cfg.get("sfx_volume", 0.9)),
                                   score_volume=cfg.get("short_music_volume"),
                                   cinema_master=bool(cfg.get("cinema_master", False)))
    for tmp in (raw_mp4, voice_concat, score_wav, v_list, sfx_wav):
        if tmp:
            tmp.unlink(missing_ok=True)
    return out_mp4
