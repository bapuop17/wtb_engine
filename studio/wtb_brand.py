"""WTB V110 channel layer: burned subtitles, channel bug, subscribe nudge, end-card outro,
Shorts "watch the full video" CTA, verified-figure detection and the SFX cue sheet.

Deliberately depends only on Pillow + the standard library so every helper here can be
unit-tested without FFmpeg/NumPy and can never break the heavy render path on import.
"""
from __future__ import annotations

import functools
import math
import os
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

CHANNEL_NAME = "World Talk Brief"
CHANNEL_HANDLE = "@WorldTalkBrief"
CHANNEL_TAGLINE = "Global stories. Clearly explained."

YELLOW = (250, 204, 21)
WHITE = (248, 250, 252)
MUTED = (160, 174, 192)
INK = (8, 12, 20)
YT_RED = (230, 33, 23)

NUM_RE = re.compile(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?")


def channel(cfg=None):
    cfg = cfg or {}
    return {
        "name": str(cfg.get("channel_name") or CHANNEL_NAME),
        "handle": str(cfg.get("channel_handle") or CHANNEL_HANDLE),
        "tagline": str(cfg.get("channel_tagline") or CHANNEL_TAGLINE),
    }


# ---------------------------------------------------------------------------
# Fonts (self-contained so this module never imports the NumPy render stack)
# ---------------------------------------------------------------------------
_BOLD = [
    "/usr/share/fonts/opentype/inter/InterDisplay-ExtraBold.otf",
    "/usr/share/fonts/truetype/inter/Inter-Bold.ttf",
    "/usr/share/fonts/opentype/inter/Inter-Bold.otf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]
_REG = [
    "/usr/share/fonts/opentype/inter/Inter-Regular.otf",
    "/usr/share/fonts/truetype/inter/Inter-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "C:/Windows/Fonts/arial.ttf",
]


@functools.lru_cache(maxsize=64)
def font(size, bold=True):
    env = os.getenv("WTB_FONT_BOLD" if bold else "WTB_FONT", "")
    for path in [env] + (_BOLD if bold else _REG):
        if path and Path(path).exists():
            try:
                return ImageFont.truetype(path, max(10, int(size)))
            except Exception:
                continue
    try:
        return ImageFont.load_default(size=max(10, int(size)))
    except TypeError:  # very old Pillow
        return ImageFont.load_default()


def _clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def _ease(t):
    t = _clamp(t)
    return 1.0 - (1.0 - t) ** 3


def _ease_back(t):
    t = _clamp(t)
    c1 = 1.70158
    return 1.0 + (c1 + 1.0) * (t - 1.0) ** 3 + c1 * (t - 1.0) ** 2


def _wrap(draw, words, f, max_w):
    lines, cur = [], []
    for w in words:
        test = " ".join(cur + [w])
        if cur and draw.textlength(test, font=f) > max_w:
            lines.append(cur)
            cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(cur)
    return lines


# ---------------------------------------------------------------------------
# Verified numbers (never display a number that is not in the cited evidence)
# ---------------------------------------------------------------------------
def numbers_in(text):
    return set(NUM_RE.findall(str(text or "").replace(",", "")))


def beat_evidence_text(beat, facts):
    out = []
    for fid in beat.get("fact_ids") or []:
        f = facts.get(fid)
        if not f:
            continue
        out.append(str(f.get("claim", "")))
        out.extend(str(e.get("quote", "")) for e in f.get("evidence", []))
    return " ".join(out)


_UNIT_WORDS = {
    "percent": "%", "per cent": "%", "%": "%",
    "trillion": "T", "billion": "B", "million": "M", "thousand": "K",
}
_LABEL_STOP = {"the", "a", "an", "of", "and", "to", "in", "on", "for", "at", "by", "with", "from", "that", "this",
               "is", "are", "was", "were", "has", "have", "had", "it", "its", "their", "his", "her", "per"}
_FIG_RE = re.compile(
    r"(?P<pre>[$€£₹])?\s?(?P<num>\d[\d,]*(?:\.\d+)?)\s?(?P<unit>%|percent|per cent|trillion|billion|million|thousand)?",
    re.I,
)


_CAL_DATE_RE = re.compile(
    r"\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|"
    r"Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?\s+\d{1,2}(?:st|nd|rd|th)?\b|"
    r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|"
    r"Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?\b|"
    r"\b(?:Article|Section|Chapter|Part|Phase|Clause|Paragraph)\s+\d{1,3}\b",
    re.I,
)


def find_verified_figure(narration, evidence_text):
    """Return the first spoken figure that also appears in the cited evidence, or None.

    Years (1900-2100), calendar day dates ('August 31'), legal sections ('Article 5'), and zero are ignored."""
    ev = numbers_in(evidence_text)
    text = _CAL_DATE_RE.sub(" ", str(narration or ""))
    for m in _FIG_RE.finditer(text):
        raw = m.group("num").replace(",", "")
        if raw not in ev:
            continue
        try:
            value = float(raw)
        except ValueError:
            continue
        if value == 0 or (raw.isdigit() and len(raw) == 4 and 1900 <= value <= 2100 and not m.group("pre") and not m.group("unit")):
            continue
        unit_raw = (m.group("unit") or "").lower()
        suffix = _UNIT_WORDS.get(unit_raw, "")
        prefix = m.group("pre") or ""
        # V138: Skip bare single/two-digit model or mission numbers (e.g. "Apollo 9", "Chang'e-7") with no currency/unit!
        if not prefix and not suffix and value < 100:
            prev_txt = text[max(0, m.start() - 18) : m.start()].lower()
            if re.search(r"(?:apollo|chang'?e|artemis|falcon|starship|phase|step|part|chapter|tier|level|mark|mk|v|model|series|block|group|g|f|su|mig|b|s)[\s\-]*$", prev_txt) or value < 10:
                continue
        tail = text[m.end():]
        label_words = []
        for w in re.findall(r"[A-Za-z][A-Za-z'-]*", tail)[:4]:
            if w.lower() in _LABEL_STOP and not label_words:
                continue
            if w.lower() in _LABEL_STOP:
                break
            label_words.append(w)
            if len(label_words) >= 2:
                break
        currency = {"dollars": "$", "dollar": "$", "usd": "$", "euros": "€", "euro": "€", "pounds": "£"}
        if label_words and label_words[0].lower() in currency and not prefix:
            prefix = currency[label_words[0].lower()]
            label_words = label_words[1:]
        return {
            "value": value,
            "raw": raw,
            "prefix": prefix,
            "suffix": suffix,
            "is_percent": suffix == "%",
            "display": f"{prefix}{m.group('num').strip(',.;:')}{suffix}",
            "label": " ".join(label_words).upper(),
        }
    return None


def verified_metrics(metrics, evidence_text):
    """Keep only stat_callout metrics whose digits occur in the beat's cited evidence."""
    ev = numbers_in(evidence_text)
    kept = []
    for m in metrics or []:
        if not isinstance(m, dict):
            continue
        nums = numbers_in(m.get("value", ""))
        if nums and nums <= ev:
            kept.append(m)
    return kept


# ---------------------------------------------------------------------------
# Subtitles (word-timed when the voice provider gives timings)
# ---------------------------------------------------------------------------
def build_caption_chunks(narration, audio, duration=None, max_words=6):
    audio = audio or {}
    dur = float(duration or audio.get("duration") or 1.0)
    words = []
    timings = audio.get("timings") or []
    if isinstance(timings, list) and len(timings) >= 2:
        for w in timings:
            txt = str(w.get("text") or "").strip()
            if not txt:
                continue
            st = float(w.get("start") or 0.0)
            en = float(w.get("end") or st + 0.2)
            words.append({"text": txt, "start": st, "end": max(en, st + 0.05)})
    if not words:
        tokens = str(narration or "").split()
        if not tokens:
            return []
        weights = [max(2.0, float(len(t))) + (2.5 if t.endswith((".", "!", "?", ",")) else 0.0) for t in tokens]
        total = sum(weights) or 1.0
        speak = max(0.5, dur - 0.16)
        t = 0.0
        for tok, wt in zip(tokens, weights):
            d = speak * wt / total
            words.append({"text": tok, "start": t, "end": t + d})
            t += d
    chunks, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        end_sentence = w["text"].endswith((".", "!", "?"))
        soft_break = w["text"].endswith((",", ";", ":")) and len(cur) >= 3
        if len(cur) >= max_words or end_sentence or soft_break or i == len(words) - 1:
            chunks.append({"start": cur[0]["start"], "end": cur[-1]["end"], "words": list(cur)})
            cur = []
    for a, b in zip(chunks, chunks[1:]):
        a["show_until"] = max(a["end"], b["start"])
    if chunks:
        chunks[-1]["show_until"] = max(chunks[-1]["end"] + 0.35, dur)
    return chunks


@functools.lru_cache(maxsize=4)
def _bottom_scrim(w, h):
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    y0 = int(h * 0.78)
    for y in range(y0, h):
        a = int(120 * ((y - y0) / max(1, h - y0)) ** 1.6)
        d.line((0, y, w, y), fill=(0, 0, 0, a))
    return layer


def draw_long_captions(im, chunks, t, accent=YELLOW):
    """V139 Fancy Kinetic Broadcast Subtitles: frosted dark-glass pill, smooth spring slide-in, glowing crimson active-word pill & pop scale."""
    if not chunks:
        return im
    cue = None
    for c in chunks:
        if c["start"] - 0.05 <= t < c.get("show_until", c["end"]):
            cue = c
            break
    if cue is None:
        return im
    w, h = im.size
    s = h / 1080.0
    base = im.convert("RGBA")
    base = Image.alpha_composite(base, _bottom_scrim(w, h))
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    # Smooth spring slide-up + alpha fade on each new caption chunk
    dt_in = max(0.0, t - float(cue["start"]))
    in_p = min(1.0, dt_in / 0.14)
    ease_in = 1.0 - (1.0 - in_p) ** 3
    dy_in = int((1.0 - ease_in) * 16 * s)
    alpha_scale = max(0.25, ease_in)

    f = font(int(h * 0.038), True)
    f_act = font(int(h * 0.041), True)
    stroke = max(2, int(h * 0.0028))
    texts = [x["text"] for x in cue["words"]]
    active = -1
    act_dt = 0.0
    for i, x in enumerate(cue["words"]):
        if x["start"] <= t:
            active = i
            act_dt = max(0.0, t - float(x["start"]))

    lines = _wrap(d, texts, f, w * 0.72)[:2]
    line_h = int(f.size * 1.38)
    space = d.textlength(" ", font=f) + int(4 * s)

    # Compute tight glass container bounds around wrapped lines
    line_widths = []
    idx_probe = 0
    for line in lines:
        lw = 0.0
        for wi, word in enumerate(line):
            wf = f_act if idx_probe == active else f
            lw += d.textlength(word, font=wf) + (int(14 * s) if idx_probe == active else 0)
            if wi < len(line) - 1:
                lw += space
            idx_probe += 1
        line_widths.append(lw)

    max_lw = max(line_widths) if line_widths else 0.0
    pad_x = int(28 * s)
    pad_y = int(14 * s)
    box_w = int(max_lw) + pad_x * 2
    box_h = line_h * len(lines) + pad_y * 2 - int(6 * s)
    bx0 = (w - box_w) // 2
    by0 = int(h * 0.942) - box_h + dy_in

    # Subtle drop shadow + sleek frosted dark-glass pill backdrop
    d.rounded_rectangle(
        (bx0 + int(3 * s), by0 + int(7 * s), bx0 + box_w + int(3 * s), by0 + box_h + int(7 * s)),
        radius=int(18 * s),
        fill=(0, 0, 0, int(135 * alpha_scale)),
    )
    d.rounded_rectangle(
        (bx0, by0, bx0 + box_w, by0 + box_h),
        radius=int(18 * s),
        fill=(10, 16, 28, int(212 * alpha_scale)),
        outline=(255, 255, 255, int(48 * alpha_scale)),
        width=max(1, int(1.5 * s)),
    )
    # Subtle top accent glint bar
    d.rounded_rectangle(
        (bx0 + int(22 * s), by0, bx0 + box_w - int(22 * s), by0 + max(2, int(2.5 * s))),
        radius=2,
        fill=(220, 38, 38, int(210 * alpha_scale)),
    )

    y = by0 + pad_y - int(2 * s)
    idx = 0
    for li, line in enumerate(lines):
        x = (w - line_widths[li]) / 2.0
        for word in line:
            is_act = (idx == active)
            is_past = (active >= 0 and idx < active)
            wf = f_act if is_act else f
            ww = d.textlength(word, font=wf)
            if is_act:
                # Subtle pop-in highlight pill behind active spoken word
                pop_b = min(1.0, act_dt / 0.09)
                pill_pad_x = int((9 + 3 * pop_b) * s)
                pill_pad_y = int(4 * s)
                px0 = x - int(2 * s)
                px1 = x + ww + pill_pad_x * 2 - int(8 * s)
                py0 = y - pill_pad_y
                py1 = y + int(wf.size * 1.12) + pill_pad_y
                d.rounded_rectangle(
                    (px0, py0, px1, py1),
                    radius=int(10 * s),
                    fill=(220, 38, 38, int(242 * alpha_scale)),
                    outline=(254, 202, 202, int(145 * alpha_scale)),
                    width=max(1, int(1.2 * s)),
                )
                d.text((px0 + pill_pad_x - int(2 * s), y - int(2 * s)), word, font=wf, fill=(255, 255, 255, int(255 * alpha_scale)))
                x += (px1 - px0) + space
            else:
                col = (248, 250, 252) if is_past else (216, 224, 236)
                d.text(
                    (x, y + int(1 * s)),
                    word,
                    font=wf,
                    fill=col + (int(248 * alpha_scale),),
                    stroke_width=stroke,
                    stroke_fill=(6, 10, 18, int(225 * alpha_scale)),
                )
                x += ww + space
            idx += 1
        y += line_h
    return Image.alpha_composite(base, layer).convert("RGB")


def caption_cues_for_shorts(narration, audio, duration=None, max_words=3):
    """Chunks for big Shorts captions; each cue keeps per-word timing for the active highlight."""
    out = []
    for c in build_caption_chunks(narration, audio, duration, max_words=max_words):
        out.append({"text": " ".join(x["text"] for x in c["words"]), "start": c["start"],
                    "end": c.get("show_until", c["end"]), "words": c["words"]})
    return out


# ---------------------------------------------------------------------------
# Channel bug + subscribe nudge (long-form)
# ---------------------------------------------------------------------------
def draw_channel_bug(im, accent, name=CHANNEL_NAME):
    w, h = im.size
    base = im.convert("RGBA")
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = font(int(h * 0.019), True)
    label = name.upper()
    tw = d.textlength(label, font=f)
    pad = int(h * 0.012)
    dot = int(h * 0.007)
    x1 = int(w * 0.94)
    x0 = int(x1 - tw - pad * 3 - dot * 2)
    y0 = int(h * 0.045)
    y1 = y0 + int(f.size + pad * 1.6)
    d.rounded_rectangle((x0, y0, x1, y1), radius=int((y1 - y0) / 2), fill=(0, 0, 0, 120))
    cy = (y0 + y1) // 2
    d.ellipse((x0 + pad, cy - dot, x0 + pad + dot * 2, cy + dot), fill=tuple(accent) + (235,))
    d.text((x0 + pad * 2 + dot * 2, y0 + pad * 0.7), label, font=f, fill=(255, 255, 255, 205))
    return Image.alpha_composite(base, layer).convert("RGB")


def draw_subscribe_nudge(im, local_t, hold=4.2):
    """Small animated 'Subscribe' pill in the top-left corner (visual only, no voice)."""
    if local_t < 0 or local_t > hold:
        return im
    w, h = im.size
    enter = _ease_back(local_t / 0.45)
    leave = _clamp((hold - local_t) / 0.35)
    a = _clamp(min(1.0, enter) * leave)
    if a <= 0.01:
        return im
    base = im.convert("RGBA")
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = font(int(h * 0.026), True)
    clicked = local_t > 1.9
    label = "SUBSCRIBED" if clicked else "SUBSCRIBE"
    tw = d.textlength(label, font=f)
    x0 = int(w * 0.045 - (1 - _clamp(enter)) * w * 0.05)
    y0 = int(h * 0.10)
    bh = int(h * 0.062)
    bw = int(tw + bh * 1.4)
    col = (70, 76, 86) if clicked else YT_RED
    d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), radius=bh // 2, fill=col + (int(240 * a),))
    d.text((x0 + bh * 0.7, y0 + (bh - f.size) / 2 - 2), label, font=f, fill=(255, 255, 255, int(255 * a)))
    # bell
    bx, by, r = x0 + bw + int(bh * 0.75), y0 + bh // 2, int(bh * 0.36)
    swing = math.sin(local_t * 14) * 0.25 if clicked and local_t < 2.8 else 0.0
    d.ellipse((bx - r, by - r, bx + r, by + r), fill=(255, 255, 255, int(235 * a)))
    _draw_bell(d, bx, by, int(r * 0.62), (20, 20, 20, int(255 * a)), swing)
    # cursor click
    if 1.1 < local_t < 2.6:
        p = _ease((local_t - 1.1) / 0.7)
        cx = int(x0 + bw * 0.62 + (1 - p) * w * 0.06)
        cy = int(y0 + bh * 0.7 + (1 - p) * h * 0.06)
        _draw_cursor(d, cx, cy, int(h * 0.03), int(255 * a))
    return Image.alpha_composite(base, layer).convert("RGB")


def _draw_bell(d, cx, cy, s, fill, swing=0.0):
    off = int(s * swing)
    d.pieslice((cx - s + off, cy - s, cx + s + off, cy + s), 180, 360, fill=fill)
    d.rectangle((cx - s + off, cy - 1, cx + s + off, cy + int(s * 0.55)), fill=fill)
    d.rectangle((cx - int(s * 1.25) + off, cy + int(s * 0.45), cx + int(s * 1.25) + off, cy + int(s * 0.7)), fill=fill)
    d.ellipse((cx - int(s * 0.3) + off, cy + int(s * 0.7), cx + int(s * 0.3) + off, cy + int(s * 1.15)), fill=fill)


def _draw_cursor(d, x, y, s, alpha):
    pts = [(x, y), (x, y + s), (x + int(s * 0.28), y + int(s * 0.74)), (x + int(s * 0.5), y + int(s * 1.1)),
           (x + int(s * 0.62), y + int(s * 1.04)), (x + int(s * 0.42), y + int(s * 0.68)), (x + int(s * 0.75), y + int(s * 0.68))]
    d.polygon(pts, fill=(255, 255, 255, alpha), outline=(0, 0, 0, alpha))


# ---------------------------------------------------------------------------
# Outro end-card (long-form) and Shorts CTA
# ---------------------------------------------------------------------------
OUTRO_LINES = [
    "That is the full picture for now. If this breakdown helped you, subscribe to {name} and turn on notifications "
    "so you never miss the next deep dive.",
    "And that is where this story stands today. Subscribe to {name} for clear, sharp explainers on the biggest "
    "stories shaping our world.",
    "That is the brief. If you learned something new, hit subscribe and join {name} for the next episode, "
    "and let us know your thoughts in the comments below.",
]
SHORT_CTA_LINES = [
    "Want the full story? The complete video is on {name}. Tap our channel name below to watch it.",
    "This is just the start. The full breakdown is on {name}. Tap the channel name below to watch it.",
]


def outro_text(cfg=None, seed=0):
    ch = channel(cfg)
    return OUTRO_LINES[int(seed) % len(OUTRO_LINES)].format(name=ch["name"])


def short_cta_text(cfg=None, seed=0):
    ch = channel(cfg)
    return SHORT_CTA_LINES[int(seed) % len(SHORT_CTA_LINES)].format(name=ch["name"])


def make_outro_beat(plan, dossier, cfg=None):
    beats = plan.get("beats") or []
    facts = dossier.get("facts") or []
    fid = (beats[-1].get("fact_ids") or [None])[0] if beats else None
    if not fid and facts:
        fid = facts[0]["id"]
    nxt = len(beats) + 1
    return {
        "id": f"B{nxt:02d}",
        "chapter": "Thanks for watching",
        "narration": outro_text(cfg, seed=len(beats)),
        "fact_ids": [fid] if fid else [],
        "style": plan.get("style"),
        "is_outro": True,
        "hold_seconds": 2.4,
        "visual": {"kind": "outro", "headline": channel(cfg)["name"], "reason": "Channel end card", "data": {},
                   "v107_archetype": None},
    }


def _cover(img, w, h):
    return ImageOps.fit(img.convert("RGB"), (w, h), method=Image.Resampling.BICUBIC)


@functools.lru_cache(maxsize=8)
def _outro_bg(path, w, h):
    if path and Path(path).exists():
        try:
            bg = _cover(Image.open(path), w, h).filter(ImageFilter.GaussianBlur(radius=max(6, w // 90)))
            dark = Image.new("RGB", (w, h), INK)
            return Image.blend(bg, dark, 0.62)
        except Exception:
            pass
    base_col = (14, 20, 32)  # kept above FFmpeg blackdetect's threshold on purpose
    im = Image.new("RGB", (w, h), base_col)
    d = ImageDraw.Draw(im)
    for y in range(h):
        g = max(0.0, 1.0 - abs(y / h - 0.45) * 1.6)
        d.line((0, y, w, y), fill=(int(base_col[0] + 14 * g), int(base_col[1] + 20 * g), int(base_col[2] + 34 * g)))
    return im


def render_outro_frame(w, h, t, duration, accent, bg_path=None, cfg=None):
    ch = channel(cfg)
    im = _outro_bg(str(bg_path or ""), w, h).copy().convert("RGBA")
    # slow drift so the end card never looks frozen
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    s = h / 1080.0
    portrait = h > w
    x0 = int(w * (0.08 if not portrait else 0.08))
    yc = int(h * (0.42 if not portrait else 0.36))
    p1 = _ease(t / 0.55)
    ab = int(255 * p1)
    # accent rule + kicker
    d.rounded_rectangle((x0, yc - int(150 * s), x0 + int(90 * s * p1) + 2, yc - int(142 * s)), radius=3, fill=tuple(accent) + (ab,))
    d.text((x0, yc - int(128 * s)), "THANKS FOR WATCHING", font=font(26 * s, True), fill=tuple(accent) + (ab,))
    big = font((96 if not portrait else 84) * s, True)
    name = ch["name"].upper()
    max_w = w * (0.56 if not portrait else 0.84)
    while big.size > 30 and d.textlength(name, font=big) > max_w:
        big = font(big.size - 4, True)
    p2 = _ease((t - 0.15) / 0.6)
    d.text((x0, yc - int(84 * s) + int((1 - p2) * 24 * s)), name, font=big, fill=WHITE + (int(255 * p2),))
    p3 = _ease((t - 0.35) / 0.6)
    d.text((x0, yc + int(38 * s)), ch["tagline"], font=font(36 * s, False), fill=MUTED + (int(255 * p3),))
    d.text((x0, yc + int(90 * s)), ch["handle"], font=font(30 * s, True), fill=tuple(accent) + (int(255 * p3),))

    # subscribe button: pop in, cursor click, turns into "SUBSCRIBED" + bell
    bp = _ease_back((t - 0.7) / 0.45) if t > 0.7 else 0.0
    if bp > 0.01:
        clicked = t > 2.8
        press = 0.94 if 2.7 < t < 2.95 else 1.0
        bf = font(36 * s, True)
        label = "SUBSCRIBED" if clicked else "SUBSCRIBE"
        bw = int((d.textlength(label, font=bf) + 110 * s) * press)
        bh = int(84 * s * press)
        by = yc + int(170 * s)
        col = (72, 78, 90) if clicked else YT_RED
        a = int(255 * _clamp(bp))
        d.rounded_rectangle((x0, by, x0 + bw, by + bh), radius=bh // 2, fill=col + (a,))
        d.text((x0 + 55 * s * press, by + (bh - bf.size) / 2 - 3 * s), label, font=bf, fill=(255, 255, 255, a))
        bx, bcy, r = x0 + bw + int(70 * s), by + bh // 2, int(38 * s)
        d.ellipse((bx - r, bcy - r, bx + r, bcy + r), fill=(255, 255, 255, a))
        swing = math.sin(t * 13) * 0.25 if clicked and t < 3.8 else 0.0
        _draw_bell(d, bx, bcy, int(r * 0.6), (25, 25, 25, a), swing)
        if 1.6 < t < 3.4:
            cp = _ease((t - 1.6) / 1.0)
            cx = int(x0 + bw * 0.6 + (1 - cp) * w * 0.18)
            cy = int(by + bh * 0.65 + (1 - cp) * h * 0.14)
            _draw_cursor(d, cx, cy, int(46 * s), 255)
    # thin progress line on the bottom edge
    d.rectangle((0, h - max(3, int(5 * s)), int(w * _clamp(t / max(0.1, duration))), h), fill=tuple(accent) + (220,))
    return Image.alpha_composite(im, layer).convert("RGB")


def draw_short_cta(im, t, duration, accent, cfg=None):
    """Overlay for the last Short beat: card + bouncing arrow toward the on-screen link/channel name."""
    ch = channel(cfg)
    w, h = im.size
    s = w / 1080.0
    base = im.convert("RGBA")
    dim = Image.new("RGBA", base.size, (0, 0, 0, int(95 * _ease(t / 0.4))))
    base = Image.alpha_composite(base, dim)
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    p = _ease_back(t / 0.5)
    a = int(255 * _clamp(p))
    cx0, cx1 = int(w * 0.07), int(w * 0.93)
    cy0 = int(h * 0.15 + (1 - _clamp(p)) * 40 * s)
    cy1 = cy0 + int(330 * s)
    d.rounded_rectangle((cx0, cy0, cx1, cy1), radius=int(28 * s), fill=(10, 14, 22, int(232 * _clamp(p))),
                        outline=tuple(accent) + (a,), width=max(3, int(5 * s)))
    d.text((cx0 + 50 * s, cy0 + 42 * s), "WANT THE FULL STORY?", font=font(40 * s, True), fill=tuple(accent) + (a,))
    big = font(78 * s, True)
    txt = "WATCH THE FULL VIDEO"
    while big.size > 30 and d.textlength(txt, font=big) > (cx1 - cx0) - 100 * s:
        big = font(big.size - 4, True)
    d.text((cx0 + 50 * s, cy0 + 110 * s), txt, font=big, fill=WHITE + (a,))
    d.text((cx0 + 50 * s, cy0 + 222 * s), f"on {ch['name']}  •  {ch['handle']}", font=font(36 * s, False), fill=MUTED + (a,))
    # bouncing arrow toward the bottom-left link / channel name area
    bounce = abs(math.sin(t * 5.0)) * 26 * s
    ax = int(w * 0.16)
    ay = int(h * 0.79 + bounce)
    aw = int(54 * s)
    if t > 0.5:
        d.text((ax - aw, ay - 70 * s), "TAP HERE", font=font(34 * s, True), fill=YELLOW + (255,),
               stroke_width=3, stroke_fill=(0, 0, 0, 255))
        d.rectangle((ax - int(12 * s), ay - int(20 * s), ax + int(12 * s), ay + int(40 * s)), fill=YELLOW + (255,))
        d.polygon([(ax - aw, ay + int(40 * s)), (ax + aw, ay + int(40 * s)), (ax, ay + int(100 * s))], fill=YELLOW + (255,))
    return Image.alpha_composite(base, layer).convert("RGB")


# ---------------------------------------------------------------------------
# SFX cue sheet (pure data; audio is synthesized in audio_engine)
# ---------------------------------------------------------------------------
GRAPHIC_ARCHETYPES = {
    "filmstrip_chapter", "kinetic_statement_stack", "market_shock_curve", "ranking_bar_race", "tile_flip_matrix",
    "network_node_web", "process_flow_steps", "split_versus_panel", "news_evidence_card", "giant_counting_number",
    "two_stat_split_screen", "vertical_event_timeline",
}
NUMBER_ARCHETYPES = {"giant_counting_number", "two_stat_split_screen", "tile_flip_matrix", "ranking_bar_race", "market_shock_curve"}


def build_sfx_events(beats, gain=1.0):
    """Restrained cue sheet: hook hit, chapter whooshes, ticks on verified numbers, highlighter on evidence,
    riser into the outro. Not a whoosh on every cut (that sounds cheap)."""
    events = [{"time": 0.05, "kind": "impact_boom", "gain": 0.70 * gain}]
    t = 0.0
    last_chapter = None
    for i, b in enumerate(beats):
        vis = b.get("visual") or {}
        arch = vis.get("v107_archetype")
        kind = vis.get("kind")
        chapter = b.get("chapter")
        dur = float(b.get("duration") or 0.0)
        if b.get("is_outro"):
            events.append({"time": max(0.0, t - 1.5), "kind": "riser", "gain": 0.45 * gain, "duration": 1.5})
            events.append({"time": t + 0.75, "kind": "data_tick", "gain": 0.55 * gain})
            events.append({"time": t + 2.75, "kind": "data_tick", "gain": 0.60 * gain})
        elif i > 0 and chapter and chapter != last_chapter:
            events.append({"time": max(0.0, t - 0.18), "kind": "whoosh", "gain": 0.55 * gain})
        elif i > 0 and arch in GRAPHIC_ARCHETYPES:
            events.append({"time": max(0.0, t - 0.12), "kind": "whoosh", "gain": 0.35 * gain, "duration": 0.42})
        if arch in NUMBER_ARCHETYPES or kind in {"stat_callout", "chart"}:
            events.append({"time": t + 0.35, "kind": "data_tick", "gain": 0.55 * gain})
        elif arch == "news_evidence_card" or kind == "evidence":
            events.append({"time": t + 0.85, "kind": "highlighter", "gain": 0.55 * gain})
        elif kind == "globe":
            events.append({"time": t + 0.2, "kind": "riser", "gain": 0.35 * gain, "duration": 1.2})
        elif i > 0 and kind == "photo" and (b.get("asset") or {}).get("kind") == "photo":
            # V139: Crisp DSLR shutter click synced to documentary photo reveals + mid-beat proof photo cuts
            if i % 2 == 1:
                events.append({"time": t + 0.04, "kind": "camera_click", "gain": 0.50 * gain, "duration": 0.22})
            n_extra = len(b.get("extra_assets") or [])
            if n_extra >= 2 and dur >= 8.0:
                events.append({"time": t + dur * 0.50, "kind": "camera_click", "gain": 0.42 * gain, "duration": 0.20})
        if b.get("subscribe_nudge_at") is not None:
            events.append({"time": t + float(b["subscribe_nudge_at"]) + 1.9, "kind": "data_tick", "gain": 0.45 * gain})
        last_chapter = chapter or last_chapter
        t += dur
    return [e for e in events if e["time"] >= 0]


def pick_subscribe_nudge_beat(beats):
    """Index of a media beat around 25-40% into the video for the subscribe nudge, or None."""
    total = sum(float(b.get("duration") or 0) for b in beats)
    if total < 60:
        return None
    t = 0.0
    for i, b in enumerate(beats):
        d = float(b.get("duration") or 0)
        arch = (b.get("visual") or {}).get("v107_archetype")
        if 0.25 * total <= t <= 0.45 * total and d >= 6 and arch in {"spotlight_zoom_frame", "pull_quote_highlight"} and not b.get("is_outro"):
            return i
        t += d
    return None
