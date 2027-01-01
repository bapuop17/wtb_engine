"""V141 Custom Composite Thumbnail Studio (1280x720) — 100% Original Part-by-Part Assembly.

Never reuses third-party YouTube thumbnails or text-cluttered news screenshots.
Builds every thumbnail from scratch by combining:
  1. Custom topic-matched backdrop (3D regional map shifted cleanly to the right visual zone OR volumetric studio lighting)
  2. Strict anti-text/anti-chyron/anti-swatch scrubbed hero subject with automatic 8% edge-watermark crop & studio color pop
  3. High-CTR 2-3 word mobile-legible hook + verified stat proof badge + subtle WTB corner monogram (strict YouTube timestamp safe-zone)
"""
from __future__ import annotations

import re
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from . import v120_geonews_map_cinema as v120
from . import wtb_brand


_BAD_THUMB_TOKENS = (
    "ytimg", "youtube", "thumbnail", "thumb", "poster", "banner", "chyron",
    "breaking", "forbes", "cgtn", "ndtv", "wion", "bbc", "cnn", "foxnews",
    "reuters", "aljazeera", "france24", "timesnow", "republic", "firstpost",
    "infographic", "chart", "meme", "logo", "swatch", "palette", "clipart",
    "quote card", "tweet", "screenshot", "headline", "text", "watermark",
    "shutterstock", "getty", "alamy", "istock", "depositphotos",
)


def _load_font(size: int, bold: bool = True):
    return v120._load_font(max(12, int(size)), bold=bold)


def _has_baked_text_banner(im: Image.Image) -> bool:
    """Fast NumPy edge-density & flat-swatch detector to reject chyrons, pre-made thumbnails, or color swatches."""
    try:
        arr = np.asarray(im.convert("L").resize((320, 180), Image.Resampling.BILINEAR), dtype=np.float32)
        # Reject flat color swatches / blank graphics
        if float(arr.std()) < 18.0:
            return True
        gx = np.abs(np.diff(arr, axis=1))
        gy = np.abs(np.diff(arr, axis=0))
        bot_edges = float((gx[136:, :] > 36.0).mean())
        top_edges = float((gx[:40, :] > 36.0).mean())
        mid_edges = float((gx[48:130, :] > 36.0).mean())
        bot_bar = float((gy[126:156, :].mean(axis=1) > 24.0).any())
        top_bar = float((gy[22:48, :].mean(axis=1) > 24.0).any())
        if bot_bar and bot_edges > 0.13:
            return True
        if top_bar and top_edges > 0.13:
            return True
        if bot_edges > 0.22 and bot_edges > mid_edges * 1.40:
            return True
        if top_edges > 0.22 and top_edges > mid_edges * 1.40:
            return True
        return False
    except Exception:
        return False


def _is_clean_photo_part(im: Image.Image, asset: dict) -> bool:
    """Rejects low-res, extreme-aspect logos, third-party news chyrons, or text-cluttered images."""
    w, h = im.size
    if w < 640 or h < 360:
        return False
    ar = w / max(1.0, float(h))
    if ar < 0.72 or ar > 2.45:
        return False
    meta = " ".join(
        str(asset.get(k) or "")
        for k in ("url", "page_url", "caption", "creator", "provider", "label")
    ).lower()
    if any(tok in meta for tok in _BAD_THUMB_TOKENS):
        return False
    if _has_baked_text_banner(im):
        return False
    return True


def _trim_edge_watermarks(im: Image.Image, margin: float = 0.06) -> Image.Image:
    """Crops 6% off all 4 outer edges to physically strip any subtle corner agency bugs/borders."""
    w, h = im.size
    dx = int(w * margin)
    dy = int(h * margin)
    if w - 2 * dx >= 400 and h - 2 * dy >= 240:
        return im.crop((dx, dy, w - dx, h - dy))
    return im


_GENERIC_SCENIC_TOKENS = (
    "skyline", "cityscape", "downtown", "riverfront", "river", "sunset", "sunrise",
    "bridge", "highway", "corridor", "hallway", "interior", "wall", "building exterior",
    "street view", "aerial view", "park", "trees", "clouds", "landscape",
    "theater", "theatre", "cinema", "stage", "concert", "audience", "auditorium",
    "beach", "sword", "knight", "medieval", "anime", "cartoon", "silhouette", "cpi journalism",
)
_THUMB_STOP = {"the", "and", "for", "with", "from", "that", "this", "how", "why", "into", "over", "world", "talk", "brief", "hours", "days", "nobody", "explain"}


def _pick_clean_subject_part(plan: dict, topic: str = "", title: str = "") -> tuple[Image.Image | None, tuple | None]:
    """V148 Topic-Aware Subject Selector: prefers photos matching the story subject, penalizes generic skylines/walls."""
    from .render import _score_thumbnail_candidate

    topic_txt = f"{topic} {title}".lower()
    topic_kw = {w for w in re.findall(r"[a-z]{3,}", topic_txt) if w not in _THUMB_STOP}
    is_tech_or_cyber = any(k in topic_txt for k in ("iphone", "hack", "cyber", "malware", "exploit", "ai", "chip", "software", "smartphone", "apple", "google", "device", "quantum", "semiconductor"))

    best = None
    seen = set()
    for b in plan.get("beats") or []:
        if b.get("is_outro"):
            continue
        cand_assets = [b.get("asset")] + list(b.get("extra_assets") or [])
        for asset in cand_assets:
            if not isinstance(asset, dict) or asset.get("kind") != "photo":
                continue
            p_str = asset.get("path")
            if not p_str or p_str in seen:
                continue
            seen.add(p_str)
            p = Path(p_str)
            if not p.exists():
                continue
            try:
                im = Image.open(p).convert("RGB")
                if not _is_clean_photo_part(im, asset):
                    continue
                im = _trim_edge_watermarks(im, margin=0.06)
                score, face_box = _score_thumbnail_candidate(im)
                meta = " ".join(str(asset.get(k) or "") for k in ("label", "caption", "query", "url", "page_url", "provider")).lower()
                kw_hits = sum(1 for kw in topic_kw if kw in meta)
                score += kw_hits * 2.5
                # V157: Always prefer real press photos over AI reconstructions on YouTube thumbnails
                if "ai documentary" in meta or "visual reconstruction" in meta:
                    score -= 12.0
                if is_tech_or_cyber and kw_hits == 0 and any(tok in meta for tok in _GENERIC_SCENIC_TOKENS):
                    score -= 4.5
                if best is None or score > best[0]:
                    best = (score, im, face_box)
            except Exception:
                continue
            if len(seen) >= 18:
                break
    if best is not None and best[0] > -1.0:
        return best[1], best[2]
    return None, None


def _build_studio_backdrop(w: int, h: int, accent=(220, 38, 38)) -> Image.Image:
    """Dramatic dark-studio volumetric gradient with diagonal spotlight beam, editorial grid & crimson/blue atmosphere."""
    y = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    x = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    # Main volumetric spotlight on right subject zone (x=0.74, y=0.42)
    dist = np.sqrt(((x - 0.74) * 1.12) ** 2 + ((y - 0.42) * 1.32) ** 2)
    spot = np.clip(1.0 - dist * 1.12, 0.0, 1.0) ** 1.55
    # Subtle diagonal light shaft from upper-right
    beam = np.clip(1.0 - np.abs((x - 0.58) * 0.9 - (y - 0.15) * 0.55) * 2.4, 0.0, 1.0) ** 2.0 * 0.35
    r = np.clip(7 + 12 * (1.0 - x) + accent[0] * (0.36 * spot + 0.25 * beam), 0, 255).astype(np.uint8)
    g = np.clip(12 + 16 * (1.0 - x) + accent[1] * 0.22 * spot + 24 * spot + 18 * beam, 0, 255).astype(np.uint8)
    b = np.clip(24 + 26 * (1.0 - x) + accent[2] * 0.28 * spot + 44 * spot + 32 * beam, 0, 255).astype(np.uint8)
    base = Image.fromarray(np.stack([r, g, b], axis=-1), mode="RGB").convert("RGBA")

    grid = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    for gx in range(0, w, 64):
        gd.line((gx, 0, gx, h), fill=(255, 255, 255, 11), width=1)
    for gy in range(0, h, 64):
        gd.line((0, gy, w, gy), fill=(255, 255, 255, 11), width=1)
    # Subtle editorial divider line separating left typography zone from right visual stage
    gd.line((560, 48, 560, h - 48), fill=(255, 255, 255, 18), width=1)
    return Image.alpha_composite(base, grid)


def _feathered_subject_composite(
    canvas: Image.Image,
    subject: Image.Image,
    face_box=None,
    accent=(220, 38, 38),
) -> Image.Image:
    """Seamlessly composites a clean hero subject onto the right 62% with studio color pop & feathered left blend."""
    w, h = canvas.size
    subj_w = int(w * 0.62)
    cx_norm, cy_norm = 0.5, 0.32
    if face_box:
        fx, fy, fw, fh = face_box
        cx_norm = max(0.22, min(0.78, (fx + fw * 0.5) / max(1.0, subject.width)))
        cy_norm = max(0.18, min(0.62, (fy + fh * 0.42) / max(1.0, subject.height)))
    fitted = ImageOps.fit(subject, (subj_w, h), method=Image.Resampling.LANCZOS, centering=(cx_norm, cy_norm))
    fitted = ImageEnhance.Contrast(fitted).enhance(1.22)
    fitted = ImageEnhance.Color(fitted).enhance(1.24)
    fitted = ImageEnhance.Sharpness(fitted).enhance(1.30)

    xs = np.linspace(0.0, 1.0, subj_w, dtype=np.float32)
    alpha_1d = np.clip((xs - 0.05) / 0.35, 0.0, 1.0) ** 1.35
    alpha_2d = np.tile((alpha_1d * 255.0).astype(np.uint8), (h, 1))
    subj_rgba = fitted.convert("RGBA")
    subj_rgba.putalpha(Image.fromarray(alpha_2d, mode="L"))

    out = canvas.convert("RGBA")
    out.alpha_composite(subj_rgba, (w - subj_w, 0))

    # Studio crimson/warm rim glow along right edge + subtle top vignette
    rim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rim)
    for i in range(135):
        a = int(58 * ((1.0 - i / 135.0) ** 2))
        rd.line((w - 1 - i, 0, w - 1 - i, h), fill=(*accent, a))
    for i in range(90):
        a = int(120 * ((1.0 - i / 90.0) ** 1.8))
        rd.line((0, h - 1 - i, w, h - 1 - i), fill=(6, 10, 18, a))
    return Image.alpha_composite(out, rim)


def _format_hook_lines(raw_hook: str, title: str) -> list[str]:
    cleaned = re.sub(r"[^A-Za-z0-9$%?!'\-\s]", " ", str(raw_hook or "")).strip()
    words = [w for w in cleaned.split() if w]
    if not words:
        fb = re.sub(r"[^A-Za-z0-9$%?!'\-\s]", " ", str(title or "THE REAL STORY")).strip()
        words = [w for w in fb.split() if len(w) > 2][:3] or ["THE", "TRUTH"]
    words = [w.upper() for w in words[:3]]
    if len(words) <= 2:
        return words
    if len(words[0]) + len(words[1]) <= len(words[2]) + 3:
        return [f"{words[0]} {words[1]}", words[2]]
    return [words[0], f"{words[1]} {words[2]}"]


def _detect_category_eyebrow(dossier: dict, title: str) -> str:
    cat = str((dossier or {}).get("category") or "").lower()
    txt = f"{cat} {title}".lower()
    if any(k in txt for k in ("missile", "strike", "war", "nato", "military", "border", "defense", "troops")):
        return "GLOBAL CONFLICT"
    if any(k in txt for k in ("sanction", "oil", "tariff", "trade", "dollar", "economy", "bank", "market", "inflation")):
        return "ECONOMIC SHIFT"
    if any(k in txt for k in ("space", "nasa", "moon", "rocket", "mars", "satellite", "orbit")):
        return "SPACE & SCIENCE"
    if any(k in txt for k in ("ai", "chip", "tech", "cyber", "semiconductor", "quantum")):
        return "TECH BREAKDOWN"
    return "GLOBAL BRIEFING"


def build_custom_thumbnail(plan: dict, dossier: dict, out_path: str | Path) -> Path:
    """Builds a 100% original 1280x720 high-CTR composite thumbnail from clean visual parts."""
    w, h = 1280, 720
    out_path = Path(out_path)
    title = str((plan or {}).get("title") or (dossier or {}).get("title") or "WORLD TALK BRIEF")
    topic = str((dossier or {}).get("topic") or title)
    hook_raw = str((plan or {}).get("thumbnail_text") or "")

    # Part 1: Gather clean visual parts (places, verified headline stat, scrubbed photo)
    places = v120.detect_places_from_text(f"{topic} {title}", max_places=2, allow_fallback=False)
    clean_photo, face_box = _pick_clean_subject_part(plan or {}, topic=topic, title=title)

    all_ev = " ".join(
        str(e.get("quote") or "")
        for f in ((dossier or {}).get("facts") or [])
        if isinstance(f, dict)
        for e in (f.get("evidence") or [])
        if isinstance(e, dict)
    )
    stat_fig = wtb_brand.find_verified_figure(f"{title} {hook_raw}", all_ev or f"{title} {hook_raw}")

    accent_red = (220, 38, 38)
    yellow_pop = (250, 204, 21)

    # Part 2: Compose original visual canvas (Map+Inset OR Clean Studio Subject OR Custom 3D Visual)
    if places and (clean_photo is None or len(places) >= 2):
        # Geopolitical / Multi-country story: Custom 3D Regional Flag Map shifted cleanly to right visual stage!
        canvas = _build_studio_backdrop(w, h, accent=accent_red)
        map_w = int(w * 0.72)
        map_im = v120.render_regional_map_frame(
            map_w, h, places, t=2.2, dur=5.0, sat_cache=None, dashed_arc=False, vehicle="none", supersample=1.0
        ).convert("RGBA")
        # Smooth left feather so map emerges cleanly from the dark-studio left text panel (ZERO text-on-flag collision!)
        xs = np.linspace(0.0, 1.0, map_w, dtype=np.float32)
        ma = np.clip((xs - 0.02) / 0.24, 0.0, 1.0) ** 1.25
        map_im.putalpha(Image.fromarray(np.tile((ma * 255.0).astype(np.uint8), (h, 1)), mode="L"))
        canvas.alpha_composite(map_im, (w - map_w, 0))

        # Sleek rim-lit subject card on upper-right (safely above YouTube's bottom-right duration timestamp!)
        if clean_photo is not None:
            pw, ph = 350, 215
            px0, py0 = w - pw - 34, 30
            sub_fit = ImageOps.fit(clean_photo, (pw, ph), method=Image.Resampling.LANCZOS, centering=(0.5, 0.30))
            sub_fit = ImageEnhance.Contrast(sub_fit).enhance(1.18)
            sub_fit = ImageEnhance.Color(sub_fit).enhance(1.20)
            sub_fit = ImageEnhance.Sharpness(sub_fit).enhance(1.22)
            # Soft glowing shadow + crimson halo
            sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            ImageDraw.Draw(sh).rounded_rectangle((px0 - 4, py0 - 4, px0 + pw + 8, py0 + ph + 10), radius=16, fill=(0, 0, 0, 215))
            canvas = Image.alpha_composite(canvas, sh.filter(ImageFilter.GaussianBlur(radius=12)))
            mask = Image.new("L", (pw, ph), 0)
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, pw, ph), radius=14, fill=255)
            s_rgba = sub_fit.convert("RGBA")
            s_rgba.putalpha(mask)
            canvas.alpha_composite(s_rgba, (px0, py0))
            cd = ImageDraw.Draw(canvas)
            cd.rounded_rectangle((px0, py0, px0 + pw, py0 + ph), radius=14, outline=(*yellow_pop, 235), width=3)
            # Corner broadcast reticles on the subject card
            cd.line((px0 - 8, py0 + 22, px0 - 8, py0 - 8, px0 + 22, py0 - 8), fill=(*accent_red, 240), width=3)
    elif clean_photo is not None:
        # Subject-driven story: Custom Dark Volumetric Studio + Seamless Feathered Hero Subject on right
        canvas = _build_studio_backdrop(w, h, accent=accent_red)
        canvas = _feathered_subject_composite(canvas, clean_photo, face_box=face_box, accent=accent_red)
    else:
        # Zero clean relevant photos available: 100% original topic-matched 3D visual centerpiece on right!
        canvas = _build_studio_backdrop(w, h, accent=accent_red)
        eyebrow_hint = _detect_category_eyebrow(dossier or {}, title)
        if eyebrow_hint == "TECH BREAKDOWN":
            globe = v120.render_3d_tech_hologram_frame(w, h, t=1.4, dur=4.0, label="", supersample=1.0).convert("RGBA")
        elif eyebrow_hint == "ECONOMIC SHIFT":
            globe = v120.render_3d_market_chart_frame(w, h, t=1.4, dur=4.0, bearish=False, label="", supersample=1.0).convert("RGBA")
        else:
            globe = v120.render_3d_globe_frame(
                w, h, places or [v120.GEO_GAZETTEER["UNITED STATES"]], t=1.2, dur=4.0, cold_open=True, supersample=1.0
            ).convert("RGBA")
        xs = np.linspace(0.0, 1.0, w, dtype=np.float32)
        ga = np.clip((xs - 0.22) / 0.34, 0.0, 1.0)
        globe.putalpha(Image.fromarray(np.tile((ga * 255).astype(np.uint8), (h, 1)), mode="L"))
        canvas = Image.alpha_composite(canvas, globe)

    # Part 3: Left-Side High-CTR Editorial Typography + Verified Stat Proof Badge + WTB Monogram
    text_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    shadow_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    td = ImageDraw.Draw(text_layer)
    sd = ImageDraw.Draw(shadow_layer)

    x_left = 64
    eyebrow = _detect_category_eyebrow(dossier or {}, title)
    f_eye = _load_font(22, bold=True)
    ew = int(td.textlength(eyebrow, font=f_eye))
    eye_y = 96
    sd.rounded_rectangle((x_left + 3, eye_y + 5, x_left + ew + 37, eye_y + 47), radius=8, fill=(0, 0, 0, 180))
    td.rounded_rectangle((x_left, eye_y, x_left + ew + 34, eye_y + 42), radius=8, fill=(*accent_red, 245))
    td.text((x_left + 17, eye_y + 7), eyebrow, font=f_eye, fill=(255, 255, 255, 255))

    lines = _format_hook_lines(hook_raw, title)
    # Keep text strictly inside left 480px safe zone so right map/subject NEVER collides!
    max_w = 485
    fsize = 124
    while fsize > 68:
        ft = _load_font(fsize, bold=True)
        if all((td.textbbox((0, 0), ln, font=ft)[2] - td.textbbox((0, 0), ln, font=ft)[0]) <= max_w for ln in lines):
            break
        fsize -= 4
    f_big = _load_font(fsize, bold=True)

    line_boxes = [td.textbbox((0, 0), ln, font=f_big) for ln in lines]
    vis_h = [max(52, bb[3] - bb[1]) for bb in line_boxes]
    vis_w = [bb[2] - bb[0] for bb in line_boxes]
    gap = 28
    curr_y = eye_y + 74

    # Vertical gold power stripe on far left
    stack_bot = curr_y + sum(vis_h) + gap * (len(lines) - 1) + (18 if len(lines) == 2 else 6)
    td.rounded_rectangle((30, curr_y - 4, 42, stack_bot), radius=6, fill=(*yellow_pop, 255))

    for idx_l, ln in enumerate(lines):
        bb = line_boxes[idx_l]
        lw, lh = vis_w[idx_l], vis_h[idx_l]
        dx = x_left - bb[0]
        dy = curr_y - bb[1]
        if len(lines) == 2 and idx_l == 1:
            px0, py0 = x_left - 16, curr_y - 14
            px1, py1 = min(575, x_left + lw + 18), curr_y + lh + 16
            sd.rounded_rectangle((px0 + 6, py0 + 10, px1 + 6, py1 + 10), radius=12, fill=(0, 0, 0, 215))
            td.rounded_rectangle((px0, py0, px1, py1), radius=12, fill=(*yellow_pop, 255))
            td.text((dx, dy), ln, font=f_big, fill=(10, 14, 24, 255))
        else:
            fill_c = (*yellow_pop, 255) if len(lines) == 1 else (255, 255, 255, 255)
            sd.text((dx + 6, dy + 10), ln, font=f_big, fill=(0, 0, 0, 235))
            td.text((dx, dy), ln, font=f_big, fill=fill_c, stroke_width=4, stroke_fill=(8, 12, 20, 245))
        curr_y += lh + gap

    # Optional Verified Stat Proof Badge below hook (strictly above bottom-left monogram, ZERO duplicate words!)
    if stat_fig and curr_y < 520:
        st_num = str(stat_fig.get("display") or stat_fig.get("raw") or "").strip()
        st_lbl_raw = str(stat_fig.get("label") or "").strip()
        hook_tokens = {re.sub(r"[^A-Z0-9]", "", w.upper()) for ln in lines for w in ln.split()}
        # Whole-word clean trim (max 2 clean words, <= 16 chars, NEVER chop mid-word like "CONF"!)
        lbl_words = [
            w for w in re.sub(r"[^A-Za-z0-9\s]", " ", st_lbl_raw).split()
            if len(w) >= 2 and re.sub(r"[^A-Z0-9]", "", w.upper()) not in hook_tokens
        ]
        st_lbl = ""
        for w_tok in lbl_words[:2]:
            cand_l = f"{st_lbl} {w_tok}".strip()
            if len(cand_l) <= 16:
                st_lbl = cand_l
        num_norm = re.sub(r"[^A-Z0-9]", "", st_num.upper())
        # Skip badge entirely if its core number is already in the hook lines
        badge_txt = "" if (num_norm and num_norm in hook_tokens and not st_lbl) else f"{st_num}  {st_lbl}".strip()
        if badge_txt:
            f_st = _load_font(32, bold=True)
            bw = int(td.textlength(badge_txt, font=f_st)) + 44
            by0 = min(535, curr_y + 18)
            sd.rounded_rectangle((x_left + 4, by0 + 8, x_left + bw + 4, by0 + 64), radius=12, fill=(0, 0, 0, 200))
            td.rounded_rectangle((x_left, by0, x_left + bw, by0 + 56), radius=12, fill=(14, 22, 38, 242), outline=(*yellow_pop, 240), width=3)
            td.text((x_left + 22, by0 + 9), badge_txt, font=f_st, fill=(*yellow_pop, 255))

    # Subtle 100% original WORLD TALK BRIEF broadcast stamp at bottom-left (safe from YouTube bottom-right timer!)
    f_wtb = _load_font(18, bold=True)
    td.rounded_rectangle((x_left, h - 54, x_left + 58, h - 26), radius=5, fill=(*accent_red, 235))
    td.text((x_left + 9, h - 51), "WTB", font=f_wtb, fill=(255, 255, 255, 255))
    td.text((x_left + 68, h - 51), "WORLD TALK BRIEF", font=f_wtb, fill=(220, 228, 240, 215))

    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=9))
    canvas = Image.alpha_composite(canvas, shadow_layer)
    canvas = Image.alpha_composite(canvas, text_layer)
    canvas = v120.apply_cinema_grade(canvas.convert("RGB"))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, quality=95, optimize=True)
    return out_path
