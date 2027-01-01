"""V159 Headless Browser Real-Media Harvester (Playwright Chromium).

When standard Python HTTP scrapers (requests/Serper/GDELT/Tavily/Brave/DDGS) are blocked
by JS rendering, anti-bot walls, or return too few real event photos, this module launches
real headless Chromium via Playwright to:
  1. Render blocked news article URLs and extract real full-res press photos (og:image / DOM imgs).
  2. Query Google Images / Bing Images directly in real Chromium for exact person/event photos.

Degrades gracefully to [] if Playwright or Chromium is unavailable (e.g., offline unit tests).
"""
from __future__ import annotations

import re
from urllib.parse import quote_plus, urlparse

_BAD_HOST_SUBSTRS = (
    "shutterstock", "gettyimages", "istockphoto", "alamy", "dreamstime", "123rf",
    "vecteezy", "depositphotos", "stockcake", "freepik", "pinterest", "pinimg",
    "bing.com", "gstatic.com", "google.com/logos", "googleusercontent.com/a/",
    "doubleclick", "facebook.com", "instagram.com", "tiktok.com", "twimg.com/emoji",
    "svg", "icon", "avatar", "sprite", "placeholder", "pixel.", "analytics",
)
_BAD_TEXT_SUBSTRS = (
    "logo", "icon", "avatar", "watermark", "clipart", "cartoon", "anime", "vector",
    "infographic", "diagram", "screenshot of tweet", "meme", "banner", "thumbnail",
    "stock illustration", "shutterstock", "getty", "alamy",
)


def _playwright_available() -> bool:
    try:
        import playwright.sync_api  # noqa: F401
        return True
    except Exception:
        return False


def _is_usable_img_url(url: str, alt: str = "") -> bool:
    if not url or not url.startswith("http"):
        return False
    low = f"{url} {alt}".lower()
    if low.endswith((".svg", ".gif", ".ico")):
        return False
    if any(b in low for b in _BAD_TEXT_SUBSTRS):
        return False
    host = (urlparse(url).hostname or "").lower()
    if not host or any(b in host for b in _BAD_HOST_SUBSTRS):
        return False
    return True


def browser_extract_article_photos(urls: list[str], max_images: int = 8, timeout_ms: int = 16000) -> list[dict]:
    """Opens JS-rendered / 403-blocked news article URLs in real Chromium to extract real press photos."""
    if not urls or not _playwright_available():
        return []
    out: list[dict] = []
    seen: set[str] = set()
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
            ctx = browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
                ),
                viewport={"width": 1440, "height": 900},
            )
            page = ctx.new_page()
            for raw_url in urls[:4]:
                if len(out) >= max_images:
                    break
                if not isinstance(raw_url, str) or not raw_url.startswith("http"):
                    continue
                try:
                    page.goto(raw_url, wait_until="domcontentloaded", timeout=timeout_ms)
                    page.wait_for_timeout(1200)
                    imgs = page.evaluate(
                        """() => {
                            const res = [];
                            const push = (u, alt, w, h) => { if (u) res.push({url: u, alt: alt || '', w: w || 0, h: h || 0}); };
                            const og = document.querySelector('meta[property="og:image"], meta[name="twitter:image"]');
                            if (og && og.content) push(og.content, document.title || '', 1280, 720);
                            for (const im of document.querySelectorAll('article img, main img, figure img, img')) {
                                const src = im.currentSrc || im.src || im.getAttribute('data-src') || '';
                                const w = im.naturalWidth || parseInt(im.getAttribute('width') || '0', 10) || 0;
                                const h = im.naturalHeight || parseInt(im.getAttribute('height') || '0', 10) || 0;
                                if (w >= 700 && h >= 400) push(src, im.alt || document.title || '', w, h);
                            }
                            return res.slice(0, 20);
                        }"""
                    )
                    host = urlparse(raw_url).hostname or "News Article"
                    for item in imgs or []:
                        u = str(item.get("url") or "").strip()
                        alt = str(item.get("alt") or "").strip()[:140]
                        if u in seen or not _is_usable_img_url(u, alt):
                            continue
                        seen.add(u)
                        out.append({
                            "provider": "Playwright Real Browser (Article)",
                            "kind": "photo",
                            "url": u,
                            "page_url": raw_url,
                            "caption": alt or host,
                            "creator": host,
                            "license": "Editorial News",
                            "license_url": raw_url,
                            "date": "recent",
                            "label": f"PRESS PHOTO • {(alt or host).upper()[:26]}",
                            "width": int(item.get("w") or 0),
                            "height": int(item.get("h") or 0),
                        })
                        if len(out) >= max_images:
                            break
                except Exception:
                    continue
            browser.close()
    except Exception:
        return []
    return out


def browser_search_real_images(query: str, max_results: int = 10, timeout_ms: int = 18000) -> list[dict]:
    """Real Chromium fallback searching Bing Images & Google Images for exact event/person photos."""
    clean_q = re.sub(r"[^\w\s-]", " ", str(query or "")).strip()
    if not clean_q or not _playwright_available():
        return []
    out: list[dict] = []
    seen: set[str] = set()
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
            ctx = browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
                ),
                viewport={"width": 1440, "height": 900},
            )
            page = ctx.new_page()

            # 1) Bing Images real DOM (`a.iusc` contains JSON `m` with full-res `murl` & `purl`!)
            try:
                bing_url = f"https://www.bing.com/images/search?q={quote_plus(clean_q + ' news photo')}&form=HDRSC2&first=1"
                page.goto(bing_url, wait_until="domcontentloaded", timeout=timeout_ms)
                page.wait_for_timeout(1500)
                items = page.evaluate(
                    """() => {
                        const out = [];
                        for (const el of document.querySelectorAll('a.iusc')) {
                            try {
                                const m = JSON.parse(el.getAttribute('m') || '{}');
                                if (m.murl) out.push({url: m.murl, page: m.purl || '', title: m.t || m.desc || ''});
                            } catch (e) {}
                        }
                        return out.slice(0, 30);
                    }"""
                )
                for it in items or []:
                    u = str(it.get("url") or "").strip()
                    t = str(it.get("title") or clean_q).strip()[:140]
                    if u in seen or not _is_usable_img_url(u, t):
                        continue
                    seen.add(u)
                    out.append({
                        "provider": "Playwright Real Browser (Bing Images)",
                        "kind": "photo",
                        "url": u,
                        "page_url": str(it.get("page") or u),
                        "caption": t,
                        "creator": urlparse(str(it.get("page") or u)).hostname or "Web News",
                        "license": "Editorial News",
                        "license_url": str(it.get("page") or u),
                        "date": "recent",
                        "label": f"REAL NEWS PHOTO • {t.upper()[:26]}",
                    })
                    if len(out) >= max_results:
                        break
            except Exception:
                pass

            # 2) Google Images real DOM fallback if Bing returned fewer than 4
            if len(out) < 4:
                try:
                    g_url = f"https://www.google.com/search?tbm=isch&q={quote_plus(clean_q + ' news photo')}"
                    page.goto(g_url, wait_until="domcontentloaded", timeout=timeout_ms)
                    page.wait_for_timeout(1800)
                    g_urls = page.evaluate(
                        """() => {
                            const found = [];
                            const rx = /"(https:\\/\\/[^"\\\\]+\\.(?:jpg|jpeg|png|webp)(?:\\?[^"\\\\]*)?)"/gi;
                            for (const sc of document.querySelectorAll('script')) {
                                const txt = sc.textContent || '';
                                if (!txt || txt.length > 400000) continue;
                                let m;
                                while ((m = rx.exec(txt)) !== null) {
                                    found.push(m[1]);
                                    if (found.length >= 60) break;
                                }
                                if (found.length >= 60) break;
                            }
                            return found;
                        }"""
                    )
                    for u in g_urls or []:
                        u = str(u).replace("\\u003d", "=").replace("\\u0026", "&").strip()
                        if u in seen or not _is_usable_img_url(u, clean_q):
                            continue
                        seen.add(u)
                        out.append({
                            "provider": "Playwright Real Browser (Google Images)",
                            "kind": "photo",
                            "url": u,
                            "page_url": u,
                            "caption": clean_q,
                            "creator": urlparse(u).hostname or "Google Images",
                            "license": "Editorial News",
                            "license_url": u,
                            "date": "recent",
                            "label": f"GOOGLE PHOTO • {clean_q.upper()[:26]}",
                        })
                        if len(out) >= max_results:
                            break
                except Exception:
                    pass

            browser.close()
    except Exception:
        return []
    return out
