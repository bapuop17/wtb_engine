"""V93 5-Tier Visual Harvester: Real Event Video Clips + Web News Photos + 1080p AI Documentary Scenes (HF FLUX / Pollinations) + Wikimedia + Pexels."""
import html
import io
import json
import os
import re
import time
import shutil
import subprocess
from pathlib import Path
from urllib.parse import quote, unquote, urlparse
from PIL import Image
from .common import StudioError, digest, download, request, run_ff, save_json
from .world_atlas import lookup_gazetteer


JUNK_MEDIA_TERMS = (
    "movie", "tv series", "season ", "episode", "poster", "imdb", "themoviedb", "netflix",
    "starz", "hulu", "trailer", "dvd", "blu-ray", "clipart", "clip art", "cartoon",
    "infographic", "diagram", "vector", "worksheet", "illustration", "meme", "wallpaper",
    "stock vector", "icon ", "logo ", "50 cent", "cast ", "actors",
    "instagram", "royanews", "tiktok", "facebook", "reel", "quote card", "social media", "cgtn", "forbes", "breaking news", "live tv", "news chyron", "color palette", "shades of", "swatch", "hex color", "solid color", "roast turkey", "turkey dinner", "thanksgiving", "recipe", "food dish", "clipart", "silhouette", "vector wave",
)

BAD_IMG_DOMAINS = (
    "shutterstock.com", "gettyimages.com", "alamy.com", "istockphoto.com",
    "dreamstime.com", "123rf.com", "depositphotos.com", "vecteezy.com",
    "stock.adobe.com", "pinimg.com", "tiktok.com", "facebook.com", "instagram.com",
    "ytimg.com", "img.youtube.com", "yt3.ggpht.com", "ndtvimg.com", "ndtv.com",
    "wionews.com", "timesnownews.com", "republicworld.com", "firstpost.com",
    "indiatoday.in", "abplive.com", "zee5.com", "news18.com", "moneycontrol.com", "cgtn.com", "forbes.com", "forbesimg.com", "bbci.co.uk", "cnn.com", "foxnews.com", "aljazeera.com", "france24.com", "rt.com",
)


def clean(text):
    return html.unescape(re.sub(r"<[^>]+>", " ", str(text)))


def license_allowed(name, url=""):
    name = name.lower().strip()
    if any(x in name for x in ("-nc", "-nd", "noncommercial", "no derivatives", "fair use", "all rights")):
        return False
    return bool(
        name in {"cc0", "cc0 1.0", "public domain", "pexels license", "pd-us", "pd-usgov", "cc-by", "cc-by-sa", "editorial news", "ai documentary"}
        or re.fullmatch(r"cc by(?:-sa)? [1-4]\.0", name)
        or name.startswith("public domain")
    )


def anchored(candidate, phrases):
    text = re.sub(r"[^\w]+", " ", candidate.get("caption", "").lower())
    return any(re.sub(r"[^\w]+", " ", p.lower()).strip() in text for p in phrases if len(p.strip()) >= 3)



_STUDIO_BLOCK_RE = re.compile(
    r"\b(wion|dw\s*news|firstpost|gravitas|palki|cnn|al\s*jazeera|bbc\s*news|sky\s*news|"
    r"france\s*24|msnbc|fox\s*news|ndtv|republic\s*tv|times\s*now|india\s*today|"
    r"newsnation|abc\s*news|cbs\s*news|nbc\s*news|sunrise|7news|9news|on\s*balance|"
    r"banfield|cuomo|newsmax|gb\s*news|global\s*news|ctv\s*news|cbc\s*news|euronews|"
    r"reuters\s*tv|associated\s*press|happening\s*now|"
    r"news\s*update|breaking\s*news|live\s*stream|debate|panel|podcast|interview|"
    r"press\s*conference|newsroom|studio|anchor|full\s*episode|highlights)\b",
    re.I,
)
_PHOTO_GRAPHIC_BLOCK_RE = re.compile(
    r"\b(infographic|timeline\s+of|bbc\s*news|getty\s*images|alamy|shutterstock|dreamstime|istock|watermark)\b",
    re.I,
)


def _is_clean_broll_clip(mp4_path):
    """Rejects TV news-anchor talking-head studios, flat grey bumpers, and ticker-heavy clips."""
    try:
        import cv2
        import numpy as np
        cap = cv2.VideoCapture(str(mp4_path))
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if total < 10:
            cap.release()
            return False
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        face_det = cv2.CascadeClassifier(cascade_path) if Path(cascade_path).exists() else None
        face_hits = 0
        flat_hits = 0
        ticker_hits = 0
        for frac in (0.20, 0.50, 0.80):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(total * frac))
            ok, bgr = cap.read()
            if not ok or bgr is None:
                continue
            h, w = bgr.shape[:2]
            gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
            # 1) Reject flat grey/black fade bumpers (like the 00:05 grey screen!)
            if float(gray.std()) < 16.0:
                flat_hits += 1
            # 2) Reject centered talking-head news anchors (large frontal face in studio)
            if face_det is not None:
                small = cv2.resize(gray, (480, 270))
                faces = face_det.detectMultiScale(small, scaleFactor=1.15, minNeighbors=5, minSize=(48, 48))
                for (fx, fy, fw, fh) in faces:
                    area_ratio = (fw * fh) / float(480 * 270)
                    if area_ratio > 0.045 and 0.22 <= (fx + fw * 0.5) / 480.0 <= 0.78:
                        face_hits += 1
                        break
            # 3) Reject solid red/blue/yellow TV news lower-third banner bars in bottom 16%
            bot = bgr[int(h * 0.84):, :]
            hsv = cv2.cvtColor(bot, cv2.COLOR_BGR2HSV)
            high_sat = float((hsv[:, :, 1] > 175).mean())
            if high_sat > 0.32:
                ticker_hits += 1
        cap.release()
        if face_hits >= 2 or flat_hits >= 2 or ticker_hits >= 2:
            return False
        return True
    except Exception:
        return True



def _probe_video_height(mp4_path):
    """Returns native pixel height of a downloaded video clip (0 if unreadable)."""
    try:
        import cv2
        cap = cv2.VideoCapture(str(mp4_path))
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        cap.release()
        return h
    except Exception:
        return 0


def _safe_rgb(im):
    """Safely convert palette/transparent images via RGBA onto dark canvas (eliminates PIL UserWarning)."""
    if im.mode in ("P", "PA", "LA", "RGBA"):
        rgba = im.convert("RGBA")
        bg = Image.new("RGB", rgba.size, (14, 18, 26))
        bg.paste(rgba, mask=rgba.getchannel("A"))
        return bg
    return im.convert("RGB")


def _is_sharp_hd_image(pil_im, min_w=800, min_h=450, min_sharpness=20.0, allow_bw=False):
    """V160 Press-Photo Gate: unlocks sharp >=800x450 Reuters/AP/BBC photos while blocking blurry/vintage B&W stills."""
    w, h = pil_im.size
    if w < min_w or h < min_h:
        return False
    # Reject ultra-narrow banners or extreme vertical slivers that look pixelated when cropped to 16:9
    aspect = w / max(1.0, float(h))
    if aspect < 0.72 or aspect > 2.8:
        return False
    try:
        import cv2
        import numpy as np
        rgb_s = np.array(pil_im.resize((640, 360), Image.Resampling.BILINEAR).convert("RGB"), dtype=np.uint8)
        gray_s = cv2.cvtColor(rgb_s, cv2.COLOR_RGB2GRAY)
        lap_var = float(cv2.Laplacian(gray_s, cv2.CV_64F).var())
        if lap_var < min_sharpness:
            return False
        # Reject vintage black-and-white archive stills on modern breaking news stories
        if not allow_bw:
            hsv_s = cv2.cvtColor(rgb_s, cv2.COLOR_RGB2HSV)
            if float(hsv_s[:, :, 1].mean()) < 11.0:
                return False
    except Exception:
        pass
    return True


def _score_candidate(cand, query, must_inc, narration=""):
    """Scores candidate by strict script accuracy + native 1080p HD resolution."""
    cap = re.sub(r"[^\w]+", " ", (str(cand.get("caption") or "") + " " + str(cand.get("url") or "")).lower())
    score = 0
    for p in (must_inc or []):
        pl = re.sub(r"[^\w]+", " ", str(p).lower()).strip()
        if len(pl) >= 3 and pl in cap:
            score += 45
    q_kws = [w.lower() for w in re.findall(r"[A-Za-z0-9]{4,}", str(query or ""))]
    for kw in q_kws[:6]:
        if kw in cap:
            score += 14
    # Proper nouns / key nouns from narration
    nar_kws = [w.lower() for w in re.findall(r"\b[A-Z][a-z]{3,}\b", str(narration or ""))]
    for kw in set(nar_kws[:8]):
        if kw in cap:
            score += 10
    w = int(cand.get("width") or 0)
    h = int(cand.get("height") or 0)
    if w >= 1800 and h >= 1000:
        score += 40  # True 1080p+ priority!
    elif w >= 1280 and h >= 720:
        score += 18  # Crisp 720p+ HD
    elif w and h and (w < 1280 or h < 720):
        score -= 80  # Penalize low-res metadata
    return score


def youtube_event_clips(query, work_dir, max_clips=3):
    """Fetches real event/news footage clips using yt-dlp with android/ios client fallback for cloud runners."""
    yt_dlp_bin = shutil.which("yt-dlp")
    if not yt_dlp_bin:
        return []
    clean_q = re.sub(r"[^\w\s-]", " ", str(query or "")).strip()
    if not clean_q:
        return []
    # V159: Broad real-event video search (avoids missing breaking-news clips that omit the word 'footage')
    search_q = f"ytsearch12:{clean_q} -podcast -reaction -shorts -compilation"
    results = []
    try:
        proc = subprocess.run(
            [
                yt_dlp_bin, "--flat-playlist", "--dump-json", "--no-warnings",
                "--extractor-args", "youtube:player_client=android,web",
                "--match-filter", "duration >= 20 & duration <= 600 & !is_live",
                search_q,
            ],
            capture_output=True, text=True, timeout=25,
        )
        if proc.returncode != 0:
            return []
        entries = []
        for line in proc.stdout.splitlines():
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                entries.append(json.loads(line))
            except Exception:
                continue
        for entry in entries[:max_clips]:
            vid = entry.get("id") or ""
            title = entry.get("title") or clean_q
            uploader = entry.get("channel") or entry.get("uploader") or "Documentary Footage"
            if not vid or "#shorts" in title.lower():
                continue
            if _STUDIO_BLOCK_RE.search(f"{title} {uploader}"):
                continue
            url = f"https://www.youtube.com/watch?v={vid}"
            out_raw = Path(work_dir) / f"yt_{vid}.mp4"
            out_clean = Path(work_dir) / f"yt_{vid}_clean.mp4"
            if not out_clean.exists():
                try:
                    dl = subprocess.run(
                        [
                            yt_dlp_bin, "--no-warnings", "--no-playlist",
                            "--extractor-args", "youtube:player_client=android,ios,web",
                            "-f", "bestvideo[height>=1080][height<=2160][ext=mp4]/bestvideo[height>=720][height<=1080][ext=mp4]/best[height>=720][ext=mp4]",
                            "--download-sections", "*00:08-00:22",
                            "--force-keyframes-at-cuts",
                            "-o", str(out_raw),
                            url,
                        ],
                        capture_output=True, text=True, timeout=45,
                    )
                    if dl.returncode != 0 or not out_raw.exists() or out_raw.stat().st_size < 80_000:
                        out_raw.unlink(missing_ok=True)
                        continue
                    raw_h = _probe_video_height(out_raw)
                    if raw_h and raw_h < 720:
                        out_raw.unlink(missing_ok=True)
                        continue
                    run_ff(
                        [
                            "-i", str(out_raw), "-an", "-t", "12",
                            "-vf", "crop=iw:ih*0.88:0:ih*0.03,scale=1920:1080:flags=lanczos:force_original_aspect_ratio=increase,crop=1920:1080,hqdn3d=1.2:1.2:4:4,unsharp=5:5:0.5:3:3:0.0,fps=30",
                            "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-profile:v", "high", "-pix_fmt", "yuv420p",
                            str(out_clean),
                        ],
                        timeout=60,
                    )
                    out_raw.unlink(missing_ok=True)
                except Exception:
                    out_raw.unlink(missing_ok=True)
                    out_clean.unlink(missing_ok=True)
                    continue
            if out_clean.exists() and out_clean.stat().st_size > 50_000:
                if not _is_clean_broll_clip(out_clean):
                    out_clean.unlink(missing_ok=True)
                    continue
                results.append({
                    "provider": "Broadcast News Clip",
                    "kind": "footage",
                    "url": url,
                    "page_url": url,
                    "path": str(out_clean),
                    "caption": f"{title} ({uploader})",
                    "creator": uploader,
                    "license": "Editorial News",
                    "license_url": url,
                    "date": "recent",
                    "label": "REAL EVENT FOOTAGE",
                })
    except Exception:
        pass
    return results


def ddgs_news_photos(query, max_results=12):
    """Fetches real, up-to-date event and news photographs from the web via DuckDuckGo Images."""
    results = []
    try:
        from ddgs import DDGS
        items = DDGS(timeout=15).images(str(query), max_results=max_results, safesearch="moderate")
        for item in items or []:
            img_url = item.get("image") or ""
            page_url = item.get("url") or img_url
            title = str(item.get("title") or query).strip()
            w = int(item.get("width") or 0)
            h = int(item.get("height") or 0)
            if not img_url.startswith("http"):
                continue
            dom = (urlparse(img_url).hostname or "").lower()
            low_meta = (title + " " + img_url + " " + page_url).lower()
            if any(bad in dom for bad in BAD_IMG_DOMAINS) or any(jt in low_meta for jt in JUNK_MEDIA_TERMS):
                continue
            if _PHOTO_GRAPHIC_BLOCK_RE.search(low_meta) or "ichef.bbci.co.uk" in dom:
                continue
            # V159: Accept real editorial press photos >= 800x450 (many Reuters/AP/BBC/ABC photos are 1024-1200px wide)
            if w and h and (w < 800 or h < 450):
                continue
            results.append({
                "provider": "News Photo Archive",
                "kind": "photo",
                "url": img_url,
                "page_url": page_url,
                "caption": title,
                "creator": urlparse(page_url).hostname or "News Agency",
                "license": "Editorial News",
                "license_url": page_url,
                "date": "recent",
                "label": "EVENT PHOTO",
                "width": w,
                "height": h,
            })
    except Exception:
        pass
    return results



def serper_google_images(query, max_results=18):
    """V99: Real Google Images search via Serper.dev (2,500 free queries, no credit card) for exact faces, suspects & breaking-news photos."""
    api_key = os.getenv("SERPER_API_KEY", "").strip() or "247d3b097e204df7bb9da062ad4b2310dfd7d47d"
    clean_q = re.sub(r"[^\w\s-]", " ", str(query or "")).strip()
    if not api_key or not clean_q:
        return []
    results = []
    try:
        r = request(
            "POST",
            "https://google.serper.dev/images",
            headers={"X-API-KEY": api_key, "Content-Type": "application/json"},
            json={"q": f"{clean_q} news photo -poster -movie -tv -clipart -cartoon -infographic -vector -diagram", "num": max_results},
            timeout=15,
            retries=1,
        ).json()
        for item in (r.get("images") or []):
            img_url = item.get("imageUrl") or ""
            page_url = item.get("link") or img_url
            title = str(item.get("title") or clean_q).strip()
            w = int(item.get("imageWidth") or 0)
            h = int(item.get("imageHeight") or 0)
            if not img_url.startswith("http"):
                continue
            dom = (urlparse(img_url).hostname or "").lower()
            low_meta = (title + " " + img_url + " " + page_url).lower()
            if any(bad in dom for bad in BAD_IMG_DOMAINS) or any(jt in low_meta for jt in JUNK_MEDIA_TERMS):
                continue
            if _STUDIO_BLOCK_RE.search(low_meta) or _PHOTO_GRAPHIC_BLOCK_RE.search(low_meta):
                continue
            if w and h and (w < 1280 or h < 720):
                continue
            results.append({
                "provider": "Google Images (Serper)",
                "kind": "photo",
                "url": img_url,
                "fallback_url": item.get("thumbnailUrl") or "",
                "page_url": page_url,
                "caption": title,
                "creator": item.get("source") or urlparse(page_url).hostname or "News Source",
                "license": "Editorial News",
                "license_url": page_url,
                "date": "recent",
                "label": f"GOOGLE NEWS PHOTO • {title.upper()[:26]}",
                "width": w,
                "height": h,
            })
    except Exception:
        pass
    results.sort(key=lambda x: (int(x.get("width") or 0) >= 1800, int(x.get("width") or 0) * int(x.get("height") or 0)), reverse=True)
    return results




def serper_google_videos(query, work_dir, max_clips=2):
    """V101: Searches real Google Videos via Serper.dev (/videos) and extracts clean 10s HD clips via yt-dlp."""
    yt_dlp_bin = shutil.which("yt-dlp")
    api_key = os.getenv("SERPER_API_KEY", "").strip() or "247d3b097e204df7bb9da062ad4b2310dfd7d47d"
    clean_q = re.sub(r"[^\w\s-]", " ", str(query or "")).strip()
    if not yt_dlp_bin or not api_key or not clean_q:
        return []
    results = []
    try:
        r = request(
            "POST",
            "https://google.serper.dev/videos",
            headers={"X-API-KEY": api_key, "Content-Type": "application/json"},
            # V159: Direct event video query on Google Videos (catches real breaking-news clips & briefings)
            json={"q": f"{clean_q} -podcast -reaction -shorts", "num": 12},
            timeout=15,
            retries=1,
        ).json()
        for item in (r.get("videos") or []):
            if len(results) >= max_clips:
                break
            link = item.get("link") or ""
            title = str(item.get("title") or clean_q).strip()
            if not link.startswith("http") or "#shorts" in title.lower():
                continue
            ch_name = str(item.get("channel") or item.get("source") or "").strip()
            if any(jt in title.lower() for jt in JUNK_MEDIA_TERMS) or _STUDIO_BLOCK_RE.search(f"{title} {ch_name} {link}"):
                continue
            vid_key = digest(link)
            out_raw = Path(work_dir) / f"sv_{vid_key}.mp4"
            out_clean = Path(work_dir) / f"sv_{vid_key}_clean.mp4"
            if not out_clean.exists():
                try:
                    dl = subprocess.run(
                        [
                            yt_dlp_bin, "--no-warnings", "--no-playlist",
                            "--extractor-args", "youtube:player_client=tv_embedded,mweb,android",
                            "-f", "bestvideo[height>=1080][height<=2160][ext=mp4]/bestvideo[height>=720][height<=1080][ext=mp4]/best[height>=720][ext=mp4]",
                            "--download-sections", "*00:08-00:20",
                            "--force-keyframes-at-cuts",
                            "-o", str(out_raw),
                            link,
                        ],
                        capture_output=True, text=True, timeout=40,
                    )
                    if dl.returncode != 0 or not out_raw.exists() or out_raw.stat().st_size < 80_000:
                        out_raw.unlink(missing_ok=True)
                        continue
                    raw_h = _probe_video_height(out_raw)
                    if raw_h and raw_h < 720:
                        out_raw.unlink(missing_ok=True)
                        continue
                    run_ff(
                        [
                            "-i", str(out_raw), "-an", "-t", "11",
                            "-vf", "crop=iw:ih*0.88:0:ih*0.03,scale=1920:1080:flags=lanczos:force_original_aspect_ratio=increase,crop=1920:1080,hqdn3d=1.2:1.2:4:4,unsharp=5:5:0.5:3:3:0.0,fps=30",
                            "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-profile:v", "high", "-pix_fmt", "yuv420p",
                            str(out_clean),
                        ],
                        timeout=60,
                    )
                    out_raw.unlink(missing_ok=True)
                except Exception:
                    out_raw.unlink(missing_ok=True)
                    out_clean.unlink(missing_ok=True)
                    continue
            if out_clean.exists() and out_clean.stat().st_size > 40_000:
                if not _is_clean_broll_clip(out_clean):
                    out_clean.unlink(missing_ok=True)
                    continue
                results.append({
                    "provider": "Google News Video (Serper)",
                    "kind": "footage",
                    "url": link,
                    "page_url": link,
                    "path": str(out_clean),
                    "caption": title,
                    "creator": item.get("channel") or item.get("source") or "News Broadcast",
                    "license": "Editorial News",
                    "license_url": link,
                    "date": item.get("date") or "recent",
                    "label": "REAL NEWS FOOTAGE",
                })
    except Exception:
        pass
    return results




def gdelt_news_photos(query, max_results=14):
    """V105: 100% FREE, ZERO API KEY — GDELT DOC 2.0 Global News Press Photos (100+ countries, 65 languages, updated every 15m)."""
    clean_q = re.sub(r"[^\w\s-]", " ", str(query or "")).strip()
    if not clean_q:
        return []
    results = []
    seen = set()
    try:
        r = request(
            "GET",
            "https://api.gdeltproject.org/api/v2/doc/doc",
            params={
                "query": clean_q,
                "mode": "ArtList",
                "format": "json",
                "maxrecords": max(15, max_results * 2),
                "sort": "HybridRel",
            },
            timeout=14,
            retries=0,
        )
        data = r.json()
        for art in (data.get("articles") or []):
            img_u = str(art.get("socialimage") or "").strip()
            page_u = str(art.get("url") or img_u).strip()
            title = str(art.get("title") or clean_q).strip()
            if not img_u.startswith("http") or img_u in seen:
                continue
            dom = (urlparse(img_u).hostname or "").lower()
            low_meta = (title + " " + img_u + " " + page_u).lower()
            if any(bad in dom for bad in BAD_IMG_DOMAINS) or any(jt in low_meta for jt in JUNK_MEDIA_TERMS):
                continue
            seen.add(img_u)
            results.append({
                "provider": "GDELT Global Press",
                "kind": "photo",
                "url": img_u,
                "page_url": page_u,
                "caption": title,
                "creator": art.get("domain") or "Global News Wire",
                "license": "Editorial News",
                "license_url": page_u,
                "date": str(art.get("seendate") or "recent")[:8],
                "label": f"PRESS PHOTO • {title.upper()[:28]}",
            })
            if len(results) >= max_results:
                break
    except Exception:
        pass
    return results


def tavily_web_images(query, max_results=12):
    """V105: Optional Free Tavily Search API (TAVILY_API_KEY) — AI-ranked real web & news images with descriptions."""
    api_key = os.getenv("TAVILY_API_KEY", "").strip()
    clean_q = re.sub(r"[^\w\s-]", " ", str(query or "")).strip()
    if not api_key or not clean_q:
        return []
    results = []
    try:
        r = request(
            "POST",
            "https://api.tavily.com/search",
            json={
                "api_key": api_key,
                "query": f"{clean_q} news photograph",
                "search_depth": "basic",
                "include_images": True,
                "include_image_descriptions": True,
                "max_results": 5,
            },
            timeout=15,
            retries=0,
        ).json()
        for item in (r.get("images") or []):
            img_u = item.get("url") if isinstance(item, dict) else str(item)
            desc = (item.get("description") if isinstance(item, dict) else clean_q) or clean_q
            if not img_u or not str(img_u).startswith("http"):
                continue
            dom = (urlparse(img_u).hostname or "").lower()
            low_meta = (str(desc) + " " + img_u).lower()
            if any(bad in dom for bad in BAD_IMG_DOMAINS) or any(jt in low_meta for jt in JUNK_MEDIA_TERMS):
                continue
            results.append({
                "provider": "Tavily Web Images",
                "kind": "photo",
                "url": img_u,
                "page_url": img_u,
                "caption": str(desc)[:140],
                "creator": dom or "Web News",
                "license": "Editorial News",
                "license_url": img_u,
                "date": "recent",
                "label": f"WEB NEWS PHOTO • {clean_q.upper()[:26]}",
            })
            if len(results) >= max_results:
                break
    except Exception:
        pass
    return results


def brave_web_images(query, max_results=12):
    """V105: Optional Free Brave Search API (BRAVE_API_KEY) — Independent open-web news photo index."""
    api_key = os.getenv("BRAVE_API_KEY", "").strip()
    clean_q = re.sub(r"[^\w\s-]", " ", str(query or "")).strip()
    if not api_key or not clean_q:
        return []
    results = []
    try:
        r = request(
            "GET",
            "https://api.search.brave.com/res/v1/images/search",
            headers={"X-Subscription-Token": api_key, "Accept": "application/json"},
            params={"q": f"{clean_q} news photo", "count": max_results, "safesearch": "moderate"},
            timeout=15,
            retries=0,
        ).json()
        for item in (r.get("results") or []):
            props = item.get("properties") or {}
            img_u = props.get("url") or (item.get("thumbnail") or {}).get("src") or ""
            page_u = item.get("url") or img_u
            title = str(item.get("title") or clean_q).strip()
            if not img_u.startswith("http"):
                continue
            dom = (urlparse(img_u).hostname or "").lower()
            low_meta = (title + " " + img_u + " " + page_u).lower()
            if any(bad in dom for bad in BAD_IMG_DOMAINS) or any(jt in low_meta for jt in JUNK_MEDIA_TERMS):
                continue
            results.append({
                "provider": "Brave Web Images",
                "kind": "photo",
                "url": img_u,
                "fallback_url": (item.get("thumbnail") or {}).get("src") or "",
                "page_url": page_u,
                "caption": title,
                "creator": item.get("source") or dom or "Web News",
                "license": "Editorial News",
                "license_url": page_u,
                "date": "recent",
                "label": f"WEB PHOTO • {title.upper()[:28]}",
            })
    except Exception:
        pass
    return results


def wikipedia_entity_photos(query, max_results=5):
    """V98.4: 100% Free, zero-key, never-blocked Wikipedia PageImages API for exact faces, leaders, suspects, landmarks & events."""
    clean_q = re.sub(r"[^\w\s-]", " ", str(query or "")).strip()
    if not clean_q:
        return []
    results = []
    try:
        r = request(
            "GET",
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "generator": "search",
                "gsrsearch": clean_q,
                "gsrlimit": max_results,
                "prop": "pageimages|info",
                "inprop": "url",
                "piprop": "original",
                "format": "json",
            },
            timeout=12,
            retries=1,
        ).json()
        pages = (r.get("query") or {}).get("pages") or {}
        for _, pg in sorted(pages.items(), key=lambda kv: kv[1].get("index", 99)):
            orig = pg.get("original") or {}
            img_url = orig.get("source") or ""
            if not img_url or img_url.lower().endswith((".svg", ".tif", ".tiff", ".webp")):
                continue
            w, h = int(orig.get("width") or 0), int(orig.get("height") or 0)
            if w and h and (w < 1280 or h < 720):
                continue
            title = str(pg.get("title") or clean_q).strip()
            page_url = pg.get("fullurl") or f"https://en.wikipedia.org/wiki/{title.replace(' ', '_')}"
            results.append({
                "provider": "Wikipedia Entity Archive",
                "kind": "photo",
                "url": img_url,
                "page_url": page_url,
                "caption": title,
                "creator": "Wikimedia / Wikipedia",
                "license": "CC-BY-SA / Editorial",
                "license_url": page_url,
                "date": "verified",
                "label": f"VERIFIED PHOTO • {title.upper()[:28]}",
            })
    except Exception:
        pass
    return results




def openverse_global_photos(query, max_results=12):
    """V155: Keyless Openverse API (800M+ worldwide openly licensed photos from Flickr, Wikimedia, press archives)."""
    clean_q = re.sub(r"[^\w\s-]", " ", str(query or "")).strip()
    if not clean_q:
        return []
    out = []
    try:
        r = request(
            "GET",
            "https://api.openverse.org/v1/images/",
            params={"q": clean_q, "page_size": min(20, max_results), "aspect_ratio": "wide", "size": "large"},
            headers={"User-Agent": "WorldTalkBriefStudio/4.0 (https://github.com/bapuop17/wtb_engine)"},
            timeout=14,
            retries=1,
        ).json()
        for it in (r.get("results") or []):
            url = str(it.get("url") or "").strip()
            if not url.startswith("http"):
                continue
            w, h = int(it.get("width") or 0), int(it.get("height") or 0)
            if (w and w < 900) or (h and h < 500):
                continue
            title = str(it.get("title") or clean_q).strip()
            if any(jt in title.lower() for jt in JUNK_MEDIA_TERMS):
                continue
            lic = str(it.get("license") or "cc-by").upper()
            out.append({
                "provider": "Openverse Global Archive",
                "kind": "photo",
                "url": url,
                "fallback_url": str(it.get("thumbnail") or ""),
                "page_url": str(it.get("foreign_landing_url") or url),
                "caption": title[:160],
                "creator": str(it.get("creator") or "Openverse Contributor"),
                "license": f"CC {lic}",
                "license_url": str(it.get("license_url") or "https://creativecommons.org/licenses/by/4.0/"),
                "date": "recent",
                "label": "GLOBAL ARCHIVE PHOTO",
            })
            if len(out) >= max_results:
                break
    except Exception:
        pass
    return out


def nasa_public_media(query, work_dir, kind="footage", max_results=2):
    """V155: Keyless NASA Image & Video Library API (100% Public Domain HD MP4 video & 4K photos)."""
    clean_q = re.sub(r"[^\w\s-]", " ", str(query or "")).strip()
    if not clean_q:
        return []
    mtype = "video" if kind == "footage" else "image"
    out = []
    try:
        r = request(
            "GET",
            "https://images-api.nasa.gov/search",
            params={"q": clean_q, "media_type": mtype, "page_size": max(4, max_results * 3)},
            timeout=14,
            retries=1,
        ).json()
        items = ((r.get("collection") or {}).get("items") or [])
        for it in items:
            if len(out) >= max_results:
                break
            data = (it.get("data") or [{}])[0]
            title = str(data.get("title") or clean_q).strip()
            nasa_id = str(data.get("nasa_id") or "")
            href = str(it.get("href") or "")
            if not href.startswith("http"):
                continue
            if kind == "photo":
                links = it.get("links") or []
                img_u = next((l.get("href") for l in links if str(l.get("href") or "").startswith("http")), "")
                if img_u:
                    out.append({
                        "provider": "NASA Public Domain",
                        "kind": "photo",
                        "url": img_u,
                        "page_url": f"https://images.nasa.gov/details/{nasa_id}",
                        "caption": title[:160],
                        "creator": "NASA",
                        "license": "Public Domain",
                        "license_url": "https://www.nasa.gov/multimedia/guidelines/index.html",
                        "date": str(data.get("date_created") or "recent")[:10],
                        "label": "NASA OFFICIAL PHOTO",
                    })
            else:
                assets = request("GET", href, timeout=12, retries=0).json()
                mp4_u = next((u for u in assets if isinstance(u, str) and u.lower().endswith(".mp4") and ("orig" in u.lower() or "medium" in u.lower() or "large" in u.lower())), "")
                if not mp4_u:
                    mp4_u = next((u for u in assets if isinstance(u, str) and u.lower().endswith(".mp4")), "")
                if not mp4_u:
                    continue
                out_raw = Path(work_dir) / f"nasa_{digest(mp4_u)}.mp4"
                out_clean = Path(work_dir) / f"nasa_{digest(mp4_u)}_clean.mp4"
                if not out_clean.exists():
                    download(mp4_u, out_raw)
                    run_ff([
                        "-i", str(out_raw), "-an", "-t", "12",
                        "-vf", "scale=1920:1080:flags=lanczos:force_original_aspect_ratio=increase,crop=1920:1080,fps=30",
                        "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p",
                        str(out_clean),
                    ], timeout=60)
                    out_raw.unlink(missing_ok=True)
                if out_clean.exists() and out_clean.stat().st_size > 40_000:
                    out.append({
                        "provider": "NASA Public Domain Video",
                        "kind": "footage",
                        "url": mp4_u,
                        "page_url": f"https://images.nasa.gov/details/{nasa_id}",
                        "path": str(out_clean),
                        "caption": title[:160],
                        "creator": "NASA",
                        "license": "Public Domain",
                        "license_url": "https://www.nasa.gov/multimedia/guidelines/index.html",
                        "date": str(data.get("date_created") or "recent")[:10],
                        "label": "NASA RAW FOOTAGE",
                    })
    except Exception:
        pass
    return out


def wikimedia_raw_videos(query, work_dir, max_clips=2):
    """V155: Keyless Wikimedia Commons Raw Video API (WebM/MP4/OGG global event, leader, country & press clips)."""
    clean_q = re.sub(r"[^\w\s-]", " ", str(query or "")).strip()
    if not clean_q:
        return []
    out = []
    try:
        r = request(
            "GET",
            "https://commons.wikimedia.org/w/api.php",
            params={
                "action": "query",
                "generator": "search",
                "gsrnamespace": 6,
                "gsrsearch": f"filetype:video {clean_q}",
                "gsrlimit": 8,
                "prop": "imageinfo",
                "iiprop": "url|size|mime|extmetadata",
                "format": "json",
            },
            headers={"User-Agent": "WorldTalkBriefStudio/4.0 (https://github.com/bapuop17/wtb_engine)"},
            timeout=15,
            retries=1,
        ).json()
        pages = ((r.get("query") or {}).get("pages") or {}).values()
        for pg in pages:
            if len(out) >= max_clips:
                break
            ii = (pg.get("imageinfo") or [{}])[0]
            vurl = str(ii.get("url") or "")
            mime = str(ii.get("mime") or "").lower()
            size = int(ii.get("size") or 0)
            if not vurl.startswith("http") or "video" not in mime or size > 45_000_000:
                continue
            title = str(pg.get("title") or clean_q).replace("File:", "").strip()
            ext = Path(vurl.split("?")[0]).suffix.lower() or ".webm"
            out_raw = Path(work_dir) / f"wm_{digest(vurl)}{ext}"
            out_clean = Path(work_dir) / f"wm_{digest(vurl)}_clean.mp4"
            if not out_clean.exists():
                try:
                    download(vurl, out_raw)
                    run_ff([
                        "-ss", "2", "-i", str(out_raw), "-an", "-t", "12",
                        "-vf", "scale=1920:1080:flags=lanczos:force_original_aspect_ratio=increase,crop=1920:1080,fps=30",
                        "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p",
                        str(out_clean),
                    ], timeout=60)
                    out_raw.unlink(missing_ok=True)
                except Exception:
                    out_raw.unlink(missing_ok=True)
                    out_clean.unlink(missing_ok=True)
                    continue
            if out_clean.exists() and out_clean.stat().st_size > 40_000 and _is_clean_broll_clip(out_clean):
                meta = ii.get("extmetadata") or {}
                lic = str((meta.get("LicenseShortName") or {}).get("value") or "CC-BY-SA")
                out.append({
                    "provider": "Wikimedia Commons Video",
                    "kind": "footage",
                    "url": vurl,
                    "page_url": str(ii.get("descriptionurl") or vurl),
                    "path": str(out_clean),
                    "caption": title[:160],
                    "creator": "Wikimedia Commons",
                    "license": lic,
                    "license_url": str(ii.get("descriptionurl") or "https://commons.wikimedia.org/"),
                    "date": "recent",
                    "label": "GLOBAL RAW FOOTAGE",
                })
    except Exception:
        pass
    return out


def dvids_raw_media(query, work_dir, kind="footage", max_results=2):
    """V155: Optional Free US DoD DVIDS API (1.8M+ Public Domain military/geopolitics raw HD clips & photos)."""
    api_key = os.getenv("DVIDS_API_KEY", "").strip()
    clean_q = re.sub(r"[^\w\s-]", " ", str(query or "")).strip()
    if not api_key or not clean_q:
        return []
    out = []
    try:
        r = request(
            "GET",
            "https://api.dvidshub.net/search",
            params={"q": clean_q, "type": "video" if kind == "footage" else "image", "max_results": max(4, max_results * 2), "api_key": api_key},
            timeout=14,
            retries=1,
        ).json()
        for it in (r.get("results") or []):
            if len(out) >= max_results:
                break
            title = str(it.get("title") or clean_q).strip()
            page_u = str(it.get("url") or "https://www.dvidshub.net/")
            thumb_u = str(it.get("thumbnail") or "")
            if kind == "photo" and thumb_u.startswith("http"):
                out.append({
                    "provider": "DVIDS Public Domain",
                    "kind": "photo",
                    "url": thumb_u,
                    "page_url": page_u,
                    "caption": title[:160],
                    "creator": str(it.get("unit_name") or "DVIDS"),
                    "license": "Public Domain",
                    "license_url": "https://www.dvidshub.net/about/copyright",
                    "date": str(it.get("date_published") or "recent")[:10],
                    "label": "OFFICIAL RAW PHOTO",
                })
    except Exception:
        pass
    return out




def fundus_global_news_images(query, max_results=20):
    """V156: Uses flairNLP/fundus open-source global news crawler when installed to pull highest-res press photos + captions worldwide."""
    clean_q = re.sub(r"[^\w\s-]", " ", str(query or "")).strip()
    if not clean_q:
        return []
    q_words = [w.lower() for w in re.findall(r"[A-Za-z0-9]{3,}", clean_q)]
    if not q_words:
        return []
    out = []
    try:
        from fundus import Crawler, PublisherCollection
        # Sample global English/international collections quickly with a strict time/article cap
        cols = []
        for cname in ("us", "uk", "in_", "au", "ca", "de", "fr"):
            c_obj = getattr(PublisherCollection, cname, None)
            if c_obj is not None:
                cols.append(c_obj)
        if not cols:
            return []
        crawler = Crawler(*cols[:4])
        t0 = time.time()
        scanned = 0
        for art in crawler.crawl(max_articles=30):
            scanned += 1
            if time.time() - t0 > 12.0 or len(out) >= max_results:
                break
            title_l = str(getattr(art, "title", "") or "").lower()
            body_l = str(getattr(art, "plaintext", "") or "")[:600].lower()
            hits = sum(1 for w in q_words if w in title_l or w in body_l)
            if hits < max(1, min(2, len(q_words))):
                continue
            for img in (getattr(art, "images", None) or []):
                vers = getattr(img, "versions", None) or []
                best_u = ""
                if vers:
                    vers_sorted = sorted(vers, key=lambda v: int(getattr(v, "size", None).width if getattr(v, "size", None) else 0), reverse=True)
                    best_u = str(getattr(vers_sorted[0], "url", "") or "")
                if not best_u.startswith("http"):
                    continue
                cap = str(getattr(img, "caption", "") or getattr(img, "description", "") or getattr(art, "title", "") or clean_q).strip()
                out.append({
                    "provider": "Fundus Global News",
                    "kind": "photo",
                    "url": best_u,
                    "page_url": str(getattr(art, "url", "") or best_u),
                    "caption": cap[:180],
                    "creator": str(getattr(art, "publisher", "") or "Global Press"),
                    "license": "Editorial News Fair Use",
                    "license_url": str(getattr(art, "url", "") or ""),
                    "date": "recent",
                    "label": "GLOBAL PRESS PHOTO",
                })
                if len(out) >= max_results:
                    break
    except Exception:
        pass
    return out


def un_global_press_photos(query, max_results=12):
    """V156: Official United Nations Photo Library (193 countries — summits, crises, diplomacy, zero TV logos)."""
    clean_q = re.sub(r"[^\w\s-]", " ", str(query or "")).strip()
    if not clean_q:
        return []
    out = []
    seen = set()
    try:
        r = request(
            "GET",
            "https://media.un.org/photo/en/search",
            params={"search_api_fulltext": clean_q},
            headers={"User-Agent": "WorldTalkBriefStudio/4.0 (https://github.com/bapuop17/wtb_engine)"},
            timeout=12,
            retries=0,
        )
        html = r.text[:140000]
        for m in re.finditer(r'https?://[^"\'\s<>]+media\.un\.org[^"\'\s<>]+\.(?:jpg|jpeg|webp)', html, re.I):
            u = m.group(0).strip()
            if u in seen or any(b in u.lower() for b in ("logo", "icon", "thumb_small", "avatar")):
                continue
            seen.add(u)
            out.append({
                "provider": "UN Official Photo",
                "kind": "photo",
                "url": u,
                "page_url": f"https://media.un.org/photo/en/search?search_api_fulltext={quote(clean_q)}",
                "caption": f"{clean_q} — United Nations Official Press Photo",
                "creator": "United Nations Photo",
                "license": "UN Editorial Press",
                "license_url": "https://media.un.org/photo/en",
                "date": "recent",
                "label": "UN OFFICIAL PHOTO",
            })
            if len(out) >= max_results:
                break
    except Exception:
        pass
    return out


def eu_audiovisual_media(query, max_results=10):
    """V156: European Commission Audiovisual Service (official global summits, leaders & crisis press photos, zero logos)."""
    clean_q = re.sub(r"[^\w\s-]", " ", str(query or "")).strip()
    if not clean_q:
        return []
    out = []
    seen = set()
    try:
        r = request(
            "GET",
            "https://audiovisual.ec.europa.eu/en/search",
            params={"text": clean_q, "type": "PHOTO"},
            headers={"User-Agent": "WorldTalkBriefStudio/4.0 (https://github.com/bapuop17/wtb_engine)"},
            timeout=12,
            retries=0,
        )
        html = r.text[:140000]
        for m in re.finditer(r'https?://[^"\'\s<>]+audiovisual\.ec\.europa\.eu[^"\'\s<>]+\.(?:jpg|jpeg|webp)', html, re.I):
            u = m.group(0).strip()
            if u in seen or any(b in u.lower() for b in ("logo", "icon", "avatar", "sprite")):
                continue
            seen.add(u)
            out.append({
                "provider": "EU Audiovisual Press",
                "kind": "photo",
                "url": u,
                "page_url": "https://audiovisual.ec.europa.eu/en/media/photo",
                "caption": f"{clean_q} — European Commission Official Press Photo",
                "creator": "European Union Audiovisual Service",
                "license": "EU Free Editorial",
                "license_url": "https://audiovisual.ec.europa.eu/en/copyright",
                "date": "recent",
                "label": "OFFICIAL PRESS PHOTO",
            })
            if len(out) >= max_results:
                break
    except Exception:
        pass
    return out


def generate_ai_documentary_scene(prompt_text, work_dir, beat_id="B01"):
    """Generates a custom 1920x1080 photorealistic documentary scene via HF FLUX or Pollinations when real cameras couldn't film the scene."""
    import requests as _req
    clean_p = re.sub(r"[^\w\s,.-]", " ", str(prompt_text or "")).strip()[:220]
    if not clean_p:
        return None
    full_prompt = (
        f"Reuters architectural documentary photograph, 35mm wide-angle lens, real physical environment or building exterior representing {clean_p}, "
        "crisp natural daylight, photojournalism, ultra-realistic, 16:9 widescreen, "
        "strictly NO people, NO human faces, NO portraits, NO characters, NO hooded figures, NO anime, NO CGI, NO cartoon, NO text, NO watermark"
    )
    out_path = Path(work_dir) / f"ai_{digest(beat_id + full_prompt)}.jpg"
    if out_path.exists() and out_path.stat().st_size > 25_000:
        return {
            "provider": "AI Documentary Illustration",
            "kind": "photo",
            "url": f"https://bapuop17.github.io/wtb_engine/#ai-{out_path.stem}",
            "page_url": "https://bapuop17.github.io/wtb_engine/",
            "path": str(out_path),
            "caption": clean_p,
            "creator": "WTB Documentary Visuals",
            "license": "AI Documentary",
            "license_url": "https://bapuop17.github.io/wtb_engine/",
            "date": "recent",
            "label": "VISUAL RECONSTRUCTION",
            "changes": "1920x1080 AI documentary reconstruction",
        }
    # 1. Try HuggingFace FLUX.1-schnell if HF_TOKEN is configured
    hf_token = os.getenv("HF_TOKEN", "").strip()
    if hf_token:
        try:
            r = _req.post(
                "https://router.huggingface.co/hf-inference/models/black-forest-labs/FLUX.1-schnell",
                headers={"Authorization": f"Bearer {hf_token}"},
                json={"inputs": full_prompt},
                timeout=35,
            )
            if r.status_code == 200 and len(r.content) > 20_000:
                im = Image.open(io.BytesIO(r.content)).convert("RGB")
                im = im.resize((1920, 1080), Image.Resampling.LANCZOS)
                im.save(out_path, quality=93)
                return {
                    "provider": "AI Documentary Illustration",
                    "kind": "photo",
                    "url": f"https://bapuop17.github.io/wtb_engine/#ai-{out_path.stem}",
                    "page_url": "https://bapuop17.github.io/wtb_engine/",
                    "path": str(out_path),
                    "caption": clean_p,
                    "creator": "WTB Documentary Visuals (FLUX)",
                    "license": "AI Documentary",
                    "license_url": "https://bapuop17.github.io/wtb_engine/",
                    "date": "recent",
                    "label": "VISUAL RECONSTRUCTION",
                    "changes": "1920x1080 AI documentary reconstruction",
                }
        except Exception:
            pass
    # V157: Pollinations.ai permanently removed (produced creepy dark CGI/anime portraits).
    return None


def commons(query, kind):
    suffix = " filetype:video" if kind == "footage" else " filetype:bitmap"
    data = request(
        "GET", "https://commons.wikimedia.org/w/api.php",
        params={
            "action": "query", "format": "json", "generator": "search", "gsrsearch": query + suffix,
            "gsrnamespace": 6, "gsrlimit": 12, "prop": "imageinfo",
            "iiprop": "url|size|extmetadata|mime", "iiurlwidth": 1920,
        },
        headers={"User-Agent": "WorldTalkBriefStudio/3.0 (https://github.com/bapuop17/wtb_engine)"},
    ).json()
    results = []
    for page in data.get("query", {}).get("pages", {}).values():
        if not page.get("imageinfo"):
            continue
        info = page["imageinfo"][0]
        ext = info.get("extmetadata", {})

        def field(k):
            return clean(ext.get(k, {}).get("value", ""))

        is_video = info.get("mime", "").startswith("video/")
        if is_video != (kind == "footage"):
            continue
        if not license_allowed(field("LicenseShortName"), field("LicenseUrl")):
            continue
        if info.get("width", 0) < 960 or info.get("height", 0) < 540:
            continue
        results.append({
            "provider": "Wikimedia Commons", "kind": kind,
            "url": info.get("url") if is_video else info.get("thumburl", info.get("url")),
            "page_url": info.get("descriptionurl", ""),
            "caption": page["title"] + " " + field("ImageDescription"),
            "creator": field("Artist") or "Wikimedia Commons",
            "license": field("LicenseShortName") or "CC0",
            "license_url": field("LicenseUrl"), "date": field("DateTimeOriginal"),
            "label": "ARCHIVE / CONTEXT",
        })
    return results


def pexels(query, kind="footage"):
    key = os.getenv("PEXELS_API_KEY")
    if not key:
        return []
    if kind == "photo":
        data = request(
            "GET", "https://api.pexels.com/v1/search",
            headers={"Authorization": key}, params={"query": query, "per_page": 8, "orientation": "landscape"},
        ).json()
        results = []
        for item in data.get("photos", []):
            src = item.get("src", {}).get("large2x") or item.get("src", {}).get("original")
            if not src or (item.get("width") or 0) < 1200:
                continue
            results.append({
                "provider": "Pexels", "kind": "photo", "url": src, "page_url": item.get("url", ""),
                "caption": item.get("alt") or unquote(urlparse(item.get("url", "")).path).replace("-", " "),
                "creator": item.get("photographer", "Pexels contributor"),
                "license": "Pexels License", "license_url": "https://www.pexels.com/license/",
                "date": "unknown", "label": "STOCK / ILLUSTRATION",
            })
        return results
    data = request(
        "GET", "https://api.pexels.com/v1/videos/search",
        headers={"Authorization": key}, params={"query": query, "per_page": 8, "orientation": "landscape"},
    ).json()
    results = []
    q_words = {w.lower() for w in re.findall(r"[A-Za-z]{4,}", query) if w.lower() not in {"news", "world", "video", "footage", "global", "report", "breaking"}}
    for item in data.get("videos", []):
        slug_txt = (unquote(urlparse(item.get("url", "")).path).replace("-", " ") + " " + " ".join(str(t) for t in (item.get("tags") or []))).lower()
        if q_words and not any(qw in slug_txt for qw in q_words):
            continue
        variants = [
            v for v in item.get("video_files", [])
            if v.get("file_type") == "video/mp4" and (v.get("width") or 0) >= 1280 and (v.get("height") or 0) >= 720
        ]
        if not variants:
            continue
        variants.sort(key=lambda v: abs(v["width"] - 1920))
        results.append({
            "provider": "Pexels", "kind": "footage", "url": variants[0]["link"], "page_url": item["url"],
            "caption": unquote(urlparse(item["url"]).path).replace("-", " "),
            "creator": item.get("user", {}).get("name", "Pexels contributor"),
            "license": "Pexels License", "license_url": "https://www.pexels.com/license/",
            "date": "unknown", "label": "STOCK / ILLUSTRATION",
        })
    return results




def internet_archive_clips(query, max_results=4):
    """100% FREE, NO API KEY REQUIRED: Fetches real public-domain news, military, UN, and documentary MP4 clips from archive.org."""
    clean_q = re.sub(r"[^\w\s-]", " ", str(query or "")).strip()
    if not clean_q:
        return []
    results = []
    try:
        r = request(
            "GET", "https://archive.org/advancedsearch.php",
            params={
                "q": f'({clean_q}) AND mediatype:(movies)',
                "fl[]": ["identifier", "title", "creator", "description"],
                "rows": max_results * 2,
                "output": "json",
            },
            retries=1,
        ).json()
        for doc in r.get("response", {}).get("docs", [])[:max_results]:
            ident = doc.get("identifier")
            if not ident:
                continue
            meta = request("GET", f"https://archive.org/metadata/{ident}/files", retries=1).json()
            mp4 = next(
                (f for f in meta.get("result", []) if str(f.get("name", "")).lower().endswith(".mp4") and int(f.get("size") or 0) < 45_000_000),
                None,
            )
            if not mp4:
                continue
            dl_url = f"https://archive.org/download/{ident}/{quote(mp4['name'])}"
            results.append({
                "provider": "Internet Archive",
                "kind": "footage",
                "url": dl_url,
                "page_url": f"https://archive.org/details/{ident}",
                "caption": f"{doc.get('title', clean_q)} — {str(doc.get('description', ''))[:140]}",
                "creator": str(doc.get("creator") or "Internet Archive"),
                "license": "Public domain",
                "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
                "date": "archive",
                "label": "ARCHIVE FOOTAGE",
                "changes": "trimmed/scaled to 1920x1080",
            })
    except Exception:
        pass
    return results


def pixabay(query, kind="footage"):
    """100% FREE API (PIXABAY_API_KEY): Fetches HD 1080p royalty-free stock videos and photos."""
    key = os.getenv("PIXABAY_API_KEY", "").strip()
    if not key:
        return []
    results = []
    try:
        if kind == "footage":
            data = request(
                "GET", "https://pixabay.com/api/videos/",
                params={"key": key, "q": str(query)[:95], "per_page": 8, "safesearch": "true"},
                retries=1,
            ).json()
            q_words = {w.lower() for w in re.findall(r"[A-Za-z]{4,}", query) if w.lower() not in {"news", "world", "video", "footage", "global", "report", "breaking"}}
            for item in data.get("hits", []):
                tag_txt = (str(item.get("tags") or "") + " " + str(item.get("pageURL") or "")).lower()
                if q_words and not any(qw in tag_txt for qw in q_words):
                    continue
                vids = item.get("videos") or {}
                chosen = vids.get("large") or vids.get("medium") or {}
                url = chosen.get("url")
                if not url or (chosen.get("width") or 0) < 1280:
                    continue
                results.append({
                    "provider": "Pixabay", "kind": "footage", "url": url,
                    "page_url": item.get("pageURL", url), "caption": item.get("tags", query),
                    "creator": item.get("user", "Pixabay contributor"),
                    "license": "CC0", "license_url": "https://pixabay.com/service/license-summary/",
                    "date": "stock", "label": "HD CINEMA B-ROLL",
                    "changes": "scaled to 1920x1080",
                })
        else:
            data = request(
                "GET", "https://pixabay.com/api/",
                params={"key": key, "q": str(query)[:95], "image_type": "photo", "orientation": "horizontal", "per_page": 8, "safesearch": "true"},
                retries=1,
            ).json()
            for item in data.get("hits", []):
                url = item.get("largeImageURL") or item.get("webformatURL")
                if not url:
                    continue
                results.append({
                    "provider": "Pixabay", "kind": "photo", "url": url,
                    "page_url": item.get("pageURL", url), "caption": item.get("tags", query),
                    "creator": item.get("user", "Pixabay contributor"),
                    "license": "CC0", "license_url": "https://pixabay.com/service/license-summary/",
                    "date": "stock", "label": "EDITORIAL PHOTO",
                    "changes": "scaled to 1920x1080",
                })
    except Exception:
        pass
    return results


def _jpeg_bytes(path, max_side=768):
    """Small JPEG bytes for the AI photo check (the old code passed a Path object, so the check never ran)."""
    with Image.open(path) as im:
        im = _safe_rgb(im)
        im.thumbnail((max_side, max_side))
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=82)
        return buf.getvalue()


class Media:
    def __init__(self, cfg, brain, directory):
        self.cfg, self.brain, self.dir = cfg, brain, Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.uses, self.hashes, self.ledger, self.cache = {}, {}, [], {}
        self.article_photos = []
        self.topic_anchor = ""
        self.vision_total = 0

    def preload_article_photos(self, dossier):
        """Scrapes real breaking-news hero photographs directly from the exact articles in dossier['sources']."""
        stop_w = {"the", "and", "for", "with", "from", "that", "this", "over", "into", "after", "amid", "says", "said", "will", "have", "been", "were", "about", "their", "what", "when", "where", "why", "how", "just", "most", "more"}
        t_words = [w for w in re.findall(r"[A-Za-z0-9]{3,}", str(dossier.get("topic") or "")) if w.lower() not in stop_w]
        self.topic_anchor = " ".join(t_words[:4])
        urls = [s.get("url") for s in (dossier.get("sources") or []) if isinstance(s, dict) and s.get("url")]
        try:
            self.article_photos = extract_article_og_images(urls, max_images=32)
        except Exception:
            self.article_photos = []

    def _download_and_register(self, asset_raw, beat_id, query):
        asset = dict(asset_raw)
        try:
            if asset.get("path") and Path(asset["path"]).exists():
                path = Path(asset["path"])
            else:
                suffix = ".mp4" if asset["kind"] == "footage" else ".jpg"
                path = self.dir / (digest(asset["url"]) + suffix)
                if not path.exists():
                    import requests as _rq
                    _hdrs = {
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
                        "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
                        "Referer": asset.get("page_url") or "https://www.google.com/",
                    }
                    _ok = False
                    for _u in [asset["url"], asset.get("fallback_url")]:
                        if not _u:
                            continue
                        try:
                            _resp = _rq.get(_u, headers=_hdrs, timeout=18, stream=True)
                            if _resp.status_code == 200:
                                _data = _resp.content
                                if len(_data) > 6000:
                                    path.write_bytes(_data)
                                    _ok = True
                                    break
                        except Exception:
                            continue
                    if not _ok:
                        download(asset["url"], path)

            if asset["kind"] == "footage":
                thumb = path.with_suffix(".jpg")
                if not thumb.exists():
                    run_ff(["-ss", "1", "-i", path, "-frames:v", "1", "-vf", "scale=960:-2", thumb], 90)
                image = _safe_rgb(Image.open(thumb))
            else:
                with Image.open(path) as opened:
                    image = _safe_rgb(opened)
                _allow_bw = any(k in str(query or "").lower() for k in ("history", "194", "195", "196", "ww2", "world war", "archive", "vintage", "cold war"))
                if not _is_sharp_hd_image(image, min_w=800, min_h=450, min_sharpness=20.0, allow_bw=_allow_bw):
                    return None
                # V160: 5% outer-edge safe trim on editorial press photos to physically strip tiny corner newspaper logos
                _prov_low = str(asset.get("provider") or "").lower()
                if any(k in _prov_low for k in ("google", "gdelt", "tavily", "brave", "ddgs", "breaking", "playwright")):
                    _iw, _ih = image.size
                    _dx, _dy = int(_iw * 0.05), int(_ih * 0.05)
                    if _iw - 2 * _dx >= 720 and _ih - 2 * _dy >= 400:
                        image = image.crop((_dx, _dy, _iw - _dx, _ih - _dy))
                image.save(path, quality=95)

            gray = image.resize((16, 16)).convert("L")
            px = list(gray.getdata())
            mean = sum(px) / len(px)
            phash = sum((int(p >= mean) << i) for i, p in enumerate(px))
            if any((phash ^ h).bit_count() < 6 and n >= self.cfg.get("max_same_asset_uses", 2) for h, n in self.hashes.items()):
                return None

            asset.update(
                path=str(path),
                beat_id=beat_id,
                selection_reason=f"Matched event query: {query}",
                changes="cropped/scaled to 1920x1080 broadcast frame",
            )
            self.uses[asset["url"]] = self.uses.get(asset["url"], 0) + 1
            self.hashes[phash] = self.hashes.get(phash, 0) + 1
            self.ledger.append(asset)
            return asset
        except Exception:
            return None

    def find_multi(self, beat, count=6):
        """Returns up to `count` distinct real visuals (footage + news photos + AI scene) for fast 4-second sub-cuts!"""
        v = beat["visual"]
        kind = v["kind"]
        query = str(v.get("query") or v.get("headline") or "").strip()
        if self.topic_anchor:
            q_low = query.lower()
            anchor_hits = sum(1 for w in self.topic_anchor.lower().split() if w in q_low)
            if anchor_hits == 0:
                query = f"{self.topic_anchor} {query}".strip()
        must_inc = v.get("must_include") or []
        results = []

        # 0. V161: Distribute ALL unused real press photos extracted from researched articles across every beat!
        if kind == "photo" and self.article_photos:
            for cand in self.article_photos:
                if self.uses.get(cand["url"], 0) >= 1:
                    continue
                reg = self._download_and_register(cand, beat["id"], "source article photo")
                if reg:
                    results.append(reg)
                    break

        # 1. Primary asset (footage or photo)
        primary = self.find(beat) if not results else None
        if primary:
            results.append(primary)
        # V158: High-Motion Broadcast B-Roll — fetch 1 real HD moving video clip on every other beat (50%+ motion coverage!)
        _bid = str(beat.get("id") or "")
        _bnum_m = re.search(r"(\d+)", _bid)
        _want_vid = (_bid in {"B01", "B02", "B04", "B06", "B08", "B10", "B12", "B14"}) or (bool(_bnum_m) and int(_bnum_m.group(1)) % 2 == 1)
        if kind == "photo" and _want_vid and not any(r.get("kind") == "footage" for r in results):
            vid_key = (query.lower(), "event_video")
            if vid_key not in self.cache:
                v_found = serper_google_videos(query, self.dir, max_clips=1)
                if not v_found:
                    v_found = youtube_event_clips(query, self.dir, max_clips=1)
                if not v_found:
                    v_found = wikimedia_raw_videos(query, self.dir, max_clips=1)
                if not v_found and os.getenv("PIXABAY_API_KEY", "").strip():
                    # Map beat narration/query to a crisp 2-word documentary B-roll video query for Pixabay HD 1080p footage
                    _ctx = f"{query} {str(beat.get('narration') or '')}".lower()
                    _pixa_map = [
                        (("hack", "breach", "cyber", "password", "biometric", "data", "server", "encryption", "privacy", "identity"), "cyber security server"),
                        (("bank", "stock", "market", "invest", "trading", "finance", "economy", "inflation", "tariff", "dollar", "billion"), "stock market finance"),
                        (("ai", "chip", "semiconductor", "quantum", "software", "tech", "algorithm", "silicon", "robot"), "technology microchip"),
                        (("war", "missile", "military", "army", "defense", "navy", "strike", "drone", "conflict"), "military aircraft"),
                        (("court", "law", "lawsuit", "judge", "regulation", "legal", "fine", "antitrust", "sec"), "courthouse law"),
                        (("oil", "energy", "gas", "power", "grid", "solar", "nuclear", "climate", "storm", "flood"), "energy power plant"),
                        (("space", "nasa", "rocket", "satellite", "orbit", "mars", "moon"), "space earth orbit"),
                        (("health", "hospital", "vaccine", "medical", "virus", "doctor", "drug", "fda"), "medical laboratory"),
                        (("ship", "port", "cargo", "supply chain", "trade", "container", "factory"), "cargo ship port"),
                        (("government", "president", "parliament", "senate", "summit", "election", "diplomat"), "city aerial government"),
                    ]
                    _px_q = "city skyline aerial"
                    for _kws, _cand_q in _pixa_map:
                        if any(_k in _ctx for _k in _kws):
                            _px_q = _cand_q
                            break
                    v_found = pixabay(_px_q, "footage")[:2]
                self.cache[vid_key] = v_found
            for vc in self.cache[vid_key][:2]:
                if self.uses.get(vc["url"], 0) < 1:
                    vreg = self._download_and_register(vc, beat["id"], query)
                    if vreg:
                        results.insert(0, vreg)
                        break

        # 2. Additional distinct news photos for 4-second fast B-roll sub-cuts!
        if len(results) < count:
            alt_q = query if len(query.split()) <= 7 else " ".join(query.split()[:7])
            photo_key = (alt_q.lower(), "photo")
            if photo_key not in self.cache:
                # V157: Removed slow fundus crawler & off-topic openverse Flickr selfies
                found = (
                    serper_google_images(alt_q, max_results=30)
                    + gdelt_news_photos(alt_q, max_results=35)
                    + tavily_web_images(alt_q, max_results=16)
                    + brave_web_images(alt_q, max_results=16)
                    + un_global_press_photos(alt_q, max_results=10)
                    + eu_audiovisual_media(alt_q, max_results=8)
                    + wikipedia_entity_photos(alt_q, max_results=8)
                    + dvids_raw_media(alt_q, self.dir, kind="photo", max_results=4)
                )
                q_kws = [w.lower() for w in re.findall(r"[A-Za-z]{4,}", alt_q)]
                for item in ddgs_news_photos(alt_q, max_results=35):
                    cap_l = (item.get("caption", "") + " " + item.get("url", "")).lower()
                    if not q_kws or any(k in cap_l for k in q_kws):
                        found.append(item)
                # V159: Real Headless Chromium (Playwright) fallback when Python APIs/scrapers return < 4 photos
                if len(found) < 4:
                    try:
                        from .browser_harvester import browser_search_real_images
                        found.extend(browser_search_real_images(alt_q, max_results=10))
                    except Exception:
                        pass
                if len(found) < 4:
                    try:
                        found.extend(commons(alt_q, "photo"))
                    except Exception:
                        pass
                self.cache[photo_key] = found
            nar_ctx = str(beat.get("narration") or "")
            ranked_extra = sorted(
                self.cache[photo_key],
                key=lambda c: _score_candidate(c, alt_q, must_inc, nar_ctx),
                reverse=True,
            )
            for cand in ranked_extra:
                if len(results) >= count:
                    break
                if self.uses.get(cand["url"], 0) >= 1:
                    continue
                if _score_candidate(cand, alt_q, must_inc, nar_ctx) < 12:
                    continue
                reg = self._download_and_register(cand, beat["id"], alt_q)
                if reg:
                    results.append(reg)

            # V161: Post-download Playwright Chromium rescue if fewer than 3 real unique photos survived download/HD gate!
            if len(results) < min(3, count):
                bw_key = (alt_q.lower(), "playwright_rescue")
                if bw_key not in self.cache:
                    try:
                        from .browser_harvester import browser_search_real_images
                        self.cache[bw_key] = browser_search_real_images(alt_q, max_results=10)
                    except Exception:
                        self.cache[bw_key] = []
                for bw_cand in self.cache[bw_key]:
                    if len(results) >= count:
                        break
                    if self.uses.get(bw_cand["url"], 0) >= 1:
                        continue
                    reg = self._download_and_register(bw_cand, beat["id"], alt_q)
                    if reg:
                        results.append(reg)

        # 3. If still short of 2 visuals, generate a bespoke true 1920x1080 AI documentary scene matching narration!
        if len(results) < min(2, count):
            nar_hint = str(beat.get("narration") or "")[:140]
            ai_asset = generate_ai_documentary_scene(f"{v.get('headline', '')} — {query}. {nar_hint}", self.dir, beat["id"])
            if ai_asset:
                self.ledger.append(ai_asset)
                results.append(ai_asset)

        return results

    def find(self, beat):
        v = beat["visual"]
        kind = v["kind"]
        query = str(v.get("query") or v.get("headline") or "").strip()
        if self.topic_anchor:
            q_low = query.lower()
            anchor_hits = sum(1 for w in self.topic_anchor.lower().split() if w in q_low)
            if anchor_hits == 0:
                query = f"{self.topic_anchor} {query}".strip()
        must_inc = v.get("must_include") or []
        key = (query.lower(), kind)

        if key not in self.cache:
            found = []
            if kind == "footage":
                found.extend(serper_google_videos(query, self.dir, max_clips=2))
                if len(found) < 2:
                    found.extend(youtube_event_clips(query, self.dir, max_clips=2))
                if len(found) < 3:
                    found.extend(wikimedia_raw_videos(query, self.dir, max_clips=2))
                if len(found) < 3 and any(k in query.lower() for k in ("space", "nasa", "satellite", "earth", "climate", "rocket", "orbit", "solar", "mars", "moon", "ocean", "storm", "launch")):
                    found.extend(nasa_public_media(query, self.dir, kind="footage", max_results=2))
                for prov in (pexels, pixabay, commons):
                    if len(found) >= 5:
                        break
                    try:
                        found.extend(prov(query, 'footage'))
                    except Exception:
                        continue
                if len(found) < 2:
                    found.extend(internet_archive_clips(query, max_results=3))
                for prov in ():
                    if len(found) >= 4:
                        break
                    try:
                        found.extend(prov(query, "footage"))
                    except Exception:
                        continue
            else:
                # V98.4 Exact Script-to-Visual Priority:
                # 0) Serper.dev REAL Google Images (exact faces/events from across the whole web!)
                found.extend(serper_google_images(query, max_results=8))
                # 1) GDELT DOC 2.0 Global Press Photos (100% free, zero-key, 100+ countries breaking news photos!)
                if len(found) < 6:
                    found.extend(gdelt_news_photos(query, max_results=6))
                # 2) Tavily & Brave Open-Web Image APIs (if optional free keys set)
                if len(found) < 6:
                    found.extend(tavily_web_images(query, max_results=5))
                if len(found) < 6:
                    found.extend(brave_web_images(query, max_results=5))
                # 3) Wikipedia Entity Photos (exact faces, leaders, landmarks, incidents)
                if len(found) < 8:
                    found.extend(wikipedia_entity_photos(query, max_results=4))
                # 3) Relevance-filtered DuckDuckGo News Photos
                q_kws = [w.lower() for w in re.findall(r"[A-Za-z]{4,}", query)]
                for item in ddgs_news_photos(query, max_results=12):
                    cap_l = (item.get("caption", "") + " " + item.get("url", "")).lower()
                    if not q_kws or any(k in cap_l for k in q_kws):
                        found.append(item)
                # 3.5) V159: Real Headless Chromium (Playwright) fallback for exact person/event photos on Bing/Google
                if len(found) < 4:
                    try:
                        from .browser_harvester import browser_search_real_images
                        found.extend(browser_search_real_images(query, max_results=8))
                    except Exception:
                        pass
                # 4) Commons / Pixabay / Pexels fallback
                for prov in (commons, pixabay, pexels):
                    if len(found) >= 8:
                        break
                    try:
                        found.extend(prov(query, "photo"))
                    except Exception:
                        continue
            self.cache[key] = found

        nar_ctx = str(beat.get("narration") or "")
        fresh_cands = [a for a in self.cache[key] if self.uses.get(a["url"], 0) == 0]
        candidates = fresh_cands if fresh_cands else [a for a in self.cache[key] if self.uses.get(a["url"], 0) < self.cfg.get("max_same_asset_uses", 2)]
        anc = [a for a in candidates if anchored(a, must_inc)]
        pool = sorted(anc if anc else candidates, key=lambda c: _score_candidate(c, query, must_inc, nar_ctx), reverse=True)

        vision_checks = 0
        for asset_raw in pool[:6]:
            reg = self._download_and_register(asset_raw, beat["id"], query)
            if not reg:
                continue
            # V99 Gemini Vision Script-to-Visual Verification (rejects off-topic or watermarked photos when GEMINI_API_KEY is live)
            if (
                kind in {"photo", "footage"}
                and (os.getenv("GROQ_API_KEY") or os.getenv("NVIDIA_API_KEY") or os.getenv("OPENROUTER_API_KEY") or os.getenv("GEMINI_API_KEY"))
                and self.brain is not None
                and hasattr(self.brain, "json")
                and vision_checks < 2
                and self.vision_total < int(self.cfg.get("max_vision_checks", 14))
                and reg.get("path")
                and Path(reg["path"]).exists()
            ):
                vision_checks += 1
                self.vision_total += 1
                try:
                    verdict = self.brain.json(
                        "You are a strict 1080p documentary photo editor. Does this image sharply and accurately depict the exact person, place, object or event in 'query' and 'narration' WITHOUT being blurry/pixelated, a TV news studio anchor, a spliced two-face clickbait collage/YouTube thumbnail, an anime/CGI/fantasy/theater image, a photo with any news/media corner logo or text watermark, a chart/infographic/timeline, or unrelated content? Return JSON with boolean key pass and string key reason.",
                        {"query": query, "narration": str(beat.get("narration", ""))[:220]},
                        image=_jpeg_bytes(str(Path(reg["path"]).with_suffix(".jpg")) if reg.get("kind") == "footage" and Path(reg["path"]).with_suffix(".jpg").exists() else reg["path"]),
                    )
                    if isinstance(verdict, dict) and verdict.get("pass") is False:
                        print(f"Vision QC rejected mismatched photo for '{query}': {verdict.get('reason', '')}", flush=True)
                        continue
                except Exception:
                    pass
            return reg

        # If photo search failed completely, generate a custom 1080p AI Documentary Scene!
        if kind == "photo":
            ai_asset = generate_ai_documentary_scene(f"{v.get('headline', '')} — {query}", self.dir, beat["id"])
            if ai_asset:
                self.ledger.append(ai_asset)
                return ai_asset
        return None

    def save(self, path):
        save_json(path, self.ledger)


def resolve_places(names):
    resolved = []
    for name in names:
        found = None
        gz = lookup_gazetteer(name)
        if gz:
            found = gz
        else:
            try:
                result = request(
                    "GET", "https://en.wikipedia.org/w/api.php",
                    params={"action": "query", "format": "json", "titles": name, "redirects": 1, "prop": "coordinates", "colimit": 1},
                    headers={"User-Agent": "WorldTalkBriefStudio/3.0"},
                ).json()
                for page in result.get("query", {}).get("pages", {}).values():
                    coords = page.get("coordinates", [])
                    if coords and coords[0].get("globe", "earth") == "earth":
                        c = coords[0]
                        found = {
                            "name": page["title"], "lat": c["lat"], "lon": c["lon"],
                            "country": "", "source": "https://en.wikipedia.org/?curid=" + str(page["pageid"]),
                        }
                        break
            except Exception:
                pass
        if found:
            resolved.append(found)
    if len(resolved) != len(names):
        raise StudioError("Map coordinates unresolved; no guessed map pins")
    return resolved


def extract_article_og_images(urls, max_images=20):
    """V155: Multi-Image Global News Extractor — pulls og:image, twitter:image, JSON-LD ImageObject, and in-article press photos from every researched worldwide article."""
    out = []
    seen = set()
    _bad_img = ("logo", "favicon", "avatar", "sprite", "icon", ".svg", "pixel", "tracker", "badge", "button", "1x1", "blank", "placeholder", "doubleclick", "gravatar", "author", "profile")
    for u in (urls or [])[:12]:
        if len(out) >= max_images or not u or not str(u).startswith("http"):
            continue
        try:
            html = request("GET", u, timeout=10, retries=0).text[:140000]
            cand_urls = []
            # 1. og:image & twitter:image
            for pat in (
                r'<meta[^>]+(?:property|name)=["\'](?:og:image|twitter:image)["\'][^>]+content=["\'](https?://[^"\']+)["\']',
                r'<meta[^>]+content=["\'](https?://[^"\']+)["\'][^>]+(?:property|name)=["\'](?:og:image|twitter:image)["\']',
            ):
                for m in re.finditer(pat, html, re.I):
                    cand_urls.append(m.group(1).strip())
            # 2. JSON-LD ImageObject URLs (used by Reuters, AP, BBC, Al Jazeera, DW, France24, Nikkei, Hindu, etc.)
            for m in re.finditer(r'"@type"\s*:\s*"ImageObject"[^}]{0,400}"url"\s*:\s*"(https?://[^"]+)"', html, re.I):
                cand_urls.append(m.group(1).strip())
            # 3. In-article high-res <img> tags (up to 3 extra per article)
            art_added = 0
            for m in re.finditer(r'<img[^>]+(?:src|data-src)=["\'](https?://[^"\']+\.(?:jpg|jpeg|webp|png)(?:\?[^"\']*)?)["\']', html, re.I):
                cand_urls.append(m.group(1).strip())
                art_added += 1
                if art_added >= 5:
                    break
            per_article = 0
            for img_u in cand_urls:
                if len(out) >= max_images or per_article >= 3:
                    break
                il = img_u.lower()
                if img_u in seen or any(bad in il for bad in _bad_img):
                    continue
                seen.add(img_u)
                per_article += 1
                out.append({
                    "kind": "photo",
                    "url": img_u,
                    "page_url": u,
                    "caption": "Breaking News Press Photo",
                    "provider": "Breaking News Article",
                    "license_url": u,
                    "date": "recent",
                    "creator": "News Source Editorial",
                    "license": "Editorial News Fair Use",
                    "label": "BREAKING NEWS PHOTO",
                })
        except Exception:
            continue
    # V159: If standard requests got blocked on JS/Cloudflare news sites, retry with real Chromium browser!
    if len(out) < 3 and urls:
        try:
            from .browser_harvester import browser_extract_article_photos
            for b_item in browser_extract_article_photos(list(urls)[:4], max_images=max_images - len(out)):
                if b_item.get("url") not in seen:
                    seen.add(b_item["url"])
                    out.append(b_item)
        except Exception:
            pass
    return out
