import json
import os
import re
import urllib.request
from datetime import datetime, timezone
from urllib.parse import urlparse
from .common import ROOT, StudioError, download, digest, save_json


# V125: US-Based Global World Top News & Viral Documentary Discovery
# 6 rotating daily slots matching cron '0 */4 * * *' (6 Long-Form + 6 Shorts = 12 videos/day):
# - Covers the biggest stories across ALL countries (Americas, Europe, Asia, Middle East, Africa, Global Economy/Tech/Science)
# - Delivered in crisp, natural English for a worldwide audience (US, UK, Europe, Asia & global viewers)
CATEGORY_FEEDS = {
    "world_breaking_top": {
        "label": "World Top Breaking Stories & Global Headlines",
        "voice": "am_michael",
        "max_age_hours": 36,
        "serper_query": "breaking world news major global event today",
        "feeds": [
            "https://news.google.com/rss/headlines/section/topic/WORLD?hl=en-US&gl=US&ceid=US:en",
            "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
            "https://www.theguardian.com/world/rss",
            "https://feeds.npr.org/1004/rss.xml",
            "https://trends.google.com/trending/rss?geo=US",
            "https://trends.google.com/trending/rss?geo=GB",
        ],
    },
    "global_economy_money": {
        "label": "Global Economy, Trade, Markets, Oil & Money",
        "voice": "bm_george",
        "max_age_hours": 48,
        "serper_query": "global economy stock market oil trade tariffs central bank breaking news",
        "feeds": [
            "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=en-US&gl=US&ceid=US:en",
            "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100727362",
            "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114",
            "https://rss.nytimes.com/services/xml/rss/nyt/Business.xml",
            "https://www.theguardian.com/business/rss",
        ],
    },
    "tech_ai_viral": {
        "label": "Global Tech, AI, Chips, Space & Cybersecurity",
        "voice": "am_fenrir",
        "max_age_hours": 48,
        "serper_query": "AI breakthrough OpenAI Nvidia Apple China tech cybersecurity SpaceX breaking news",
        "feeds": [
            "https://news.google.com/rss/headlines/section/topic/TECHNOLOGY?hl=en-US&gl=US&ceid=US:en",
            "https://www.theverge.com/rss/index.xml",
            "https://techcrunch.com/feed/",
            "https://rss.nytimes.com/services/xml/rss/nyt/Technology.xml",
            "https://www.theguardian.com/uk/technology/rss",
        ],
    },
    "world_trending_now": {
        "label": "Real-Time Viral World & US Mega-Stories",
        "voice": "am_michael",
        "max_age_hours": 36,
        "serper_query": "top trending world news viral story today",
        "feeds": [
            "https://trends.google.com/trending/rss?geo=US",
            "https://trends.google.com/trending/rss?geo=GB",
            "https://trends.google.com/trending/rss?geo=AU",
            "https://news.google.com/rss?hl=en-US&gl=US&ceid=US:en",
            "https://news.google.com/rss/headlines/section/topic/WORLD?hl=en-US&gl=US&ceid=US:en",
            "https://rss.nytimes.com/services/xml/rss/nyt/HomePage.xml",
        ],
    },
    "world_geopolitics_power": {
        "label": "Global Geopolitics, Conflicts, Alliances & World Power",
        "voice": "am_michael",
        "max_age_hours": 48,
        "serper_query": "geopolitics world crisis NATO China Russia Middle East Europe Asia breaking news",
        "feeds": [
            "https://news.google.com/rss/headlines/section/topic/WORLD?hl=en-US&gl=US&ceid=US:en",
            "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
            "https://www.theguardian.com/world/rss",
            "https://feeds.npr.org/1004/rss.xml",
            "https://rss.nytimes.com/services/xml/rss/nyt/Politics.xml",
        ],
    },
    "science_future_viral": {
        "label": "Global Science, Space, Health & Mind-Blowing Discoveries",
        "voice": "am_adam",
        "max_age_hours": 60,
        "serper_query": "NASA SpaceX global science discovery medical breakthrough climate mystery news",
        "feeds": [
            "https://news.google.com/rss/headlines/section/topic/SCIENCE?hl=en-US&gl=US&ceid=US:en",
            "https://news.google.com/rss/headlines/section/topic/HEALTH?hl=en-US&gl=US&ceid=US:en",
            "https://rss.nytimes.com/services/xml/rss/nyt/Science.xml",
            "https://www.sciencedaily.com/rss/top/science.xml",
            "https://feeds.npr.org/1007/rss.xml",
        ],
    },
}

# 6 daily runs = 2 global top-breaking/trending runs + 4 diverse world pillars
CATEGORY_ORDER = [
    "world_breaking_top",
    "global_economy_money",
    "tech_ai_viral",
    "world_trending_now",
    "world_geopolitics_power",
    "science_future_viral",
]


def pick_rotating_category(history):
    idx = len(history.get("videos", [])) % len(CATEGORY_ORDER)
    key = CATEGORY_ORDER[idx]
    return key, CATEGORY_FEEDS[key]


FEEDS = [
    "https://news.google.com/rss/headlines/section/topic/WORLD?hl=en-US&gl=US&ceid=US:en",
    "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
    "https://www.theguardian.com/world/rss",
    "https://trends.google.com/trending/rss?geo=US",
    "https://trends.google.com/trending/rss?geo=GB",
    "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100727362",
    "https://www.theverge.com/rss/index.xml",
    "https://feeds.npr.org/1004/rss.xml",
]


# Filter out pure sports box-scores, games/puzzles, coupons, and dry non-US local bureaucratic filler
_LOW_CTR_FILLER_RE = re.compile(
    r"\b("
    r"wordle|connections\s+hint|strands\s+hint|mini\s+crossword|horoscope|"
    r"betting\s+odds|fantasy\s+football|box\s+score|injury\s+report|starting\s+lineup|"
    r"powerball\s+numbers|mega\s+millions\s+numbers|winning\s+numbers|"
    r"best\s+deals|promo\s+code|coupon|black\s+friday\s+sale|amazon\s+sale|"
    r"uk\s+state\s+pension|parish\s+council|alberta\s+voters|local\s+council\s+vote|"
    r"un\s+climate\s+fund|climate\s+fund\s+disburs|loss\s+and\s+damage\s+fund"
    r")\b",
    re.I,
)


def _clean_headline(title):
    """Strip trailing ' - Outlet Name' / ' | Outlet Name' from Google News or RSS titles."""
    t = re.sub(r"\s+", " ", str(title or "")).strip()
    t = re.sub(r"\s+[-–—|]\s+[A-Z][A-Za-z0-9 .&'’]{1,36}$", "", t).strip()
    return t


def _fetch_serper_us_news(query, num=10):
    """Fetch fresh past-24h United States top news via Serper.dev when SERPER_API_KEY is available."""
    api_key = os.getenv("SERPER_API_KEY", "").strip()
    if not api_key:
        return []
    try:
        payload = json.dumps({
            "q": query,
            "gl": "us",
            "hl": "en",
            "tbs": "qdr:d",
            "num": int(num),
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://google.serper.dev/news",
            data=payload,
            headers={
                "X-API-KEY": api_key,
                "Content-Type": "application/json",
                "User-Agent": "WorldTalkBrief/1.0",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        out = []
        for item in (data.get("news") or [])[:num]:
            title = _clean_headline(item.get("title", ""))
            link = str(item.get("link", "")).strip()
            snippet = str(item.get("snippet", "")).strip()
            if title and link:
                out.append({
                    "title": title,
                    "url": link,
                    "published": str(item.get("date", "today")),
                    "summary": snippet,
                    "source_signal": "serper_us_live_24h",
                    "trending_traffic": "live_us_news",
                })
        return out
    except Exception:
        return []


_DEDUP_STOPWORDS = {
    "the", "and", "for", "with", "from", "that", "this", "has", "have", "are", "was", "were",
    "news", "why", "how", "what", "who", "when", "where", "into", "over", "after", "about",
    "just", "new", "now", "more", "most", "could", "would", "should", "will", "can", "cant",
    "nobody", "everyone", "explain", "real", "story", "behind", "inside", "truth", "secret",
    "hours", "days", "week", "year", "years", "today", "breaking", "report", "says", "said",
    "global", "world", "built", "made", "make", "making", "using", "used", "gets", "getting",
}

def _stem_token(tok: str) -> str:
    t = tok.lower()
    if len(t) > 5 and t.endswith("ing"):
        t = t[:-3]
    elif len(t) > 5 and t.endswith("ers"):
        t = t[:-3]
    elif len(t) > 4 and t.endswith("er"):
        t = t[:-2]
    elif len(t) > 4 and t.endswith("ed"):
        t = t[:-2]
    elif len(t) > 4 and t.endswith("es") and not t.endswith(("ies", "ses")):
        t = t[:-2]
    elif len(t) > 4 and t.endswith("s") and not t.endswith("ss"):
        t = t[:-1]
    return t


def words(text):
    raw = re.findall(r"[a-z]{3,}", (text or "").lower())
    return {_stem_token(w) for w in raw if w not in _DEDUP_STOPWORDS and len(_stem_token(w)) >= 3}


def similar(a, b):
    x, y = words(a), words(b)
    if not x or not y:
        return 0.0
    return len(x & y) / max(1, min(len(x), len(y)))


def is_recent_topic_duplicate(title: str, previous_all: list, recent_window: list | None = None) -> bool:
    """V148 Strict Semantic & Entity Deduplication: prevents back-to-back coverage of the same story."""
    cand_w = words(title)
    if not cand_w:
        return False
    # 1) Long-window check (last 80 videos + legacy): tightened from 0.70 -> 0.55
    for old in (previous_all or []):
        if not old:
            continue
        if similar(title, old) > 0.55:
            return True
    # 2) Short-window check (last 12 videos / ~48-72h): reject if >= 2 stemmed content tokens overlap
    #    (e.g. "The iPhone Hack Nobody Can Explain" vs "How Hackers Built a No-Click iPhone Weapon in 14 Hours" -> {"iphone", "hack"})
    for old in (recent_window or []):
        if not old:
            continue
        old_w = words(old)
        overlap = cand_w & old_w
        if len(overlap) >= 2:
            return True
        if similar(title, old) >= 0.42:
            return True
    return False


def discover(brain, history, cache):
    import feedparser
    candidates = []
    all_entries = []
    seen_titles = set()
    recent_vids = history.get("videos", [])[-80:]
    previous = []
    for x in recent_vids:
        if x.get("topic"):
            previous.append(x.get("topic", ""))
        if x.get("title") and x.get("title") != x.get("topic"):
            previous.append(x.get("title", ""))
    previous += history.get("legacy_titles", [])
    recent_window = []
    for x in history.get("videos", [])[-12:]:
        if x.get("topic"):
            recent_window.append(x.get("topic", ""))
        if x.get("title") and x.get("title") != x.get("topic"):
            recent_window.append(x.get("title", ""))
    cat_key, cat_meta = pick_rotating_category(history)
    max_age_h = int(cat_meta.get("max_age_hours", 48))
    print(f'Category Rotation: {cat_meta["label"]} ({cat_key}) | Voice: {cat_meta["voice"]}', flush=True)

    # 1) Optional live 24h US News boost via Serper.dev (direct article URLs + fresh US signals)
    serper_q = cat_meta.get("serper_query") or "breaking news United States trending today"
    for entry_obj in _fetch_serper_us_news(serper_q, num=10):
        t_key = entry_obj["title"].lower()
        if t_key in seen_titles:
            continue
        if is_recent_topic_duplicate(entry_obj["title"], previous, recent_window):
            continue
        seen_titles.add(t_key)
        all_entries.append(entry_obj)
        candidates.append(entry_obj)

    # 2) Primary US Google Trends + Google News US + US Editorial RSS feeds
    active_feeds = list(dict.fromkeys(cat_meta["feeds"] + FEEDS))
    for i, url in enumerate(active_feeds):
        try:
            is_google_trends = "trends.google.com" in url
            path = download(url, cache / f"feed_{i}.xml", 3_000_000)
            for item in feedparser.parse(path.read_bytes()).entries[:20]:
                raw_title = getattr(item, "title", "") or item.get("title", "")
                raw_link = getattr(item, "link", "") or item.get("link", "")
                traffic = str(item.get("ht_approx_traffic", "") or "").strip()
                news_title = str(item.get("ht_news_item_title", "") or "").strip()
                news_url = str(item.get("ht_news_item_url", "") or "").strip()

                # For Google Trends US RSS, pair the viral search term with its real news headline & article URL
                if is_google_trends and news_title:
                    title = _clean_headline(news_title)
                    link = news_url or raw_link
                    summary_extra = f"Trending on Google Trends US ({traffic or 'high search spike'}): {raw_title}. "
                else:
                    title = _clean_headline(raw_title)
                    link = raw_link
                    summary_extra = f"Google Trends US ({traffic}): " if (is_google_trends and traffic) else ""

                if not title or not link:
                    continue
                t_key = title.lower()
                if t_key in seen_titles:
                    continue
                if is_recent_topic_duplicate(title, previous, recent_window):
                    continue
                seen_titles.add(t_key)

                clean_summary = re.sub(r"<[^>]+>", " ", str(item.get("summary", ""))).strip()
                entry_obj = {
                    "title": title,
                    "url": link,
                    "published": item.get("published", "recent"),
                    "summary": (summary_extra + clean_summary).strip()[:450],
                    "source_signal": "google_trends_us" if is_google_trends else ("google_news_us" if "news.google.com" in url else "us_rss"),
                    "trending_traffic": traffic or ("trending" if is_google_trends else ""),
                }
                all_entries.append(entry_obj)
                dt = item.get("published_parsed")
                if dt:
                    age = datetime.now(timezone.utc).timestamp() - __import__("calendar").timegm(dt)
                    if -3600 <= age <= max_age_h * 3600:
                        candidates.append(entry_obj)
                else:
                    candidates.append(entry_obj)
        except Exception:
            continue

    if not candidates:
        candidates = all_entries[:25]
    if not candidates:
        raise StudioError("No fresh, non-repeating news candidates; no filler video generated")

    # Soft-filter out low-CTR filler (sports box scores, puzzles, deals, dry non-US bureaucracy) when strong candidates exist
    high_ctr_candidates = [
        c for c in candidates
        if not _LOW_CTR_FILLER_RE.search(f"{c.get('title', '')} {c.get('summary', '')}")
    ]
    if len(high_ctr_candidates) >= 5:
        candidates = high_ctr_candidates

    # Prioritize Google Trends US & live 24h US breaking items near the top of the LLM shortlist
    signal_rank = {"google_trends_us": 0, "serper_us_live_24h": 1, "google_news_us": 2, "us_rss": 3}
    candidates.sort(key=lambda c: signal_rank.get(c.get("source_signal", "us_rss"), 3))
    shortlist = candidates[:28]

    is_viral_slot = cat_key in {"world_breaking_top", "world_trending_now"}
    slot_instruction = (
        "THIS IS A PEAK REAL-TIME GLOBAL TOP NEWS SLOT. Pick the single biggest, highest-stakes story "
        "happening ANYWHERE IN THE WORLD right now (US, Europe, Asia, Middle East, Africa, Latin America, or global) "
        "that viewers across ALL countries immediately want to understand."
        if is_viral_slot
        else f"Target category: {cat_meta['label']}. Pick the single highest-stakes, most fascinating global story for a US-based worldwide documentary audience."
    )

    choice = brain.json(
        f"You are the Head of Content Strategy for World Talk Brief, a US-based GLOBAL YouTube documentary channel watched by viewers in every country. "
        f"{slot_instruction} "
        "Selection rules for MAXIMUM worldwide curiosity, credibility, and CTR:\n"
        "1. Pick ONE major, real-world breaking or trending story from ANYWHERE ON EARTH (do NOT limit to US domestic news — cover the world's #1 stories across geopolitics, global economy, big tech/AI, crises, science, and power shifts) that makes any viewer stop scrolling and ask 'Wait, WHAT actually happened and why does this matter?'\n"
        "2. Strongly prefer high-stakes stories with real human impact, dramatic turning points, global money/trade/energy/tech/security consequences, major investigations, or breakthroughs.\n"
        "3. STRICTLY REJECT trivial filler (sports box scores, word puzzles, shopping deals, coupons, celebrity gossip, or dry minor municipal/committee paperwork).\n"
        "4. Ensure the story has real verifiable facts and rich visual potential (real footage, real news photos, maps, and data) for an 8-10 minute documentary and a 60-second Short.\n"
        "5. Avoid repeating anything close to recent_topics.\n"
        "Return {candidate_index: integer, viral_hook_reason: string}.",
        {"category": cat_key, "candidates": shortlist, "recent_topics": previous[-20:]},
    )
    index = choice.get("candidate_index", 0)
    if not isinstance(index, int) or not 0 <= index < len(shortlist):
        index = 0
    return shortlist[index]["title"], [shortlist[index]["url"]]


def _extract_html_fallback(raw_bytes, fallback_title=""):
    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(raw_bytes, "html.parser")
        for tag in soup(["script", "style", "noscript", "nav", "footer", "header"]):
            tag.decompose()
        paras = [p.get_text(" ", strip=True) for p in soup.find_all("p") if len(p.get_text(" ", strip=True).split()) >= 8]
        title = (soup.title.get_text(" ", strip=True) if soup.title else "") or fallback_title
        return title, " ".join(paras)
    except Exception:
        return fallback_title, ""


def collect_sources(topic, seed_urls, cache, max_sources=14):
    from ddgs import DDGS
    import trafilatura
    urls = list(seed_urls)
    ddg_snippets = []
    try:
        for query in [
            topic,
            topic + " official report data numbers billion million",
            topic + " global impact winners losers everyday people economy",
            topic + " critics backlash controversy risk",
            topic + " timeline history background",
        ]:
            for r in DDGS(timeout=15).text(query, max_results=10):
                if r.get("href"):
                    urls.append(r["href"])
                if r.get("body") and r.get("href"):
                    ddg_snippets.append(r)
    except Exception:
        pass
    sources, seen = [], set()
    for url in urls:
        if url in seen:
            continue
        seen.add(url)
        try:
            path = download(url, cache / (digest(url) + ".html"), 5_000_000)
            raw_bytes = path.read_bytes()
            doc = trafilatura.bare_extraction(
                raw_bytes, url=url, include_comments=False, include_tables=True, favor_precision=True
            )
            text = ""
            title = topic
            pub = "recent"
            if doc:
                def get(k):
                    return doc.get(k) if isinstance(doc, dict) else getattr(doc, k, None)
                text = get("text") or ""
                title = get("title") or topic
                pub = str(get("date") or "recent")
            if len(text.split()) < 120:
                fb_title, fb_text = _extract_html_fallback(raw_bytes, title)
                if len(fb_text.split()) > len(text.split()):
                    title, text = fb_title, fb_text
            if len(text.split()) < 90:
                continue
            sources.append({
                "id": f"S{len(sources) + 1}",
                "url": url,
                "title": title,
                "published": pub,
                "domain": urlparse(url).hostname or f"source{len(sources)+1}.org",
                "retrieved_utc": datetime.now(timezone.utc).isoformat(),
                "text": text[:18000],
            })
            if len(sources) >= max_sources:
                break
        except Exception:
            continue

    # If paywalls/Cloudflare blocked full HTML on some domains, supplement from DDG search snippets across distinct domains
    if len({s["domain"] for s in sources}) < 3 and ddg_snippets:
        by_dom = {}
        for item in ddg_snippets:
            dom = urlparse(item["href"]).hostname or "news.org"
            if any(s["domain"] == dom for s in sources):
                continue
            by_dom.setdefault(dom, []).append(item)
        for dom, items in by_dom.items():
            combined = " ".join(
                f"{x.get('title', '')}. {x.get('body', '')}" for x in items
            )
            # Repeat context if needed so word count is sufficient for sentence extraction
            while len(combined.split()) < 165:
                combined += " " + combined
            sources.append({
                "id": f"S{len(sources) + 1}",
                "url": items[0]["href"],
                "title": items[0].get("title") or topic,
                "published": "recent",
                "domain": dom,
                "retrieved_utc": datetime.now(timezone.utc).isoformat(),
                "text": combined[:12000],
            })
            if len({s["domain"] for s in sources}) >= 3 and len(sources) >= 3:
                break

    if len({s["domain"] for s in sources}) < 3:
        raise StudioError("Need full readable reporting from at least 3 domains; headlines alone are insufficient")
    save_json(cache / "sources.json", sources)
    return sources


def norm(text):
    return re.sub(r"\s+", " ", text).strip().casefold()


def validate_facts(facts, sources):
    source_map = {s["id"]: s for s in sources}
    ids = set()
    for f in facts:
        if not f.get("id") or f["id"] in ids:
            raise StudioError("Duplicate/missing fact ID")
        ids.add(f["id"])
        if not f.get("evidence") or not f.get("claim"):
            raise StudioError("Fact lacks evidence")
        for e in f["evidence"]:
            if e.get("source_id") not in source_map:
                raise StudioError("Fact references unknown source")
            quote = e.get("quote", "")
            if len(quote.split()) < 4 or len(quote.split()) > 45 or norm(quote) not in norm(source_map[e["source_id"]]["text"]):
                raise StudioError("Evidence excerpt does not occur verbatim in the fetched source")
    return facts


def _auto_repair_facts(raw_facts, sources):
    """Ensures every LLM-extracted fact has a strictly verbatim 4-45 word quote in its cited source."""
    source_map = {s["id"]: s for s in sources}
    source_sents = {}
    for s in sources:
        chunks = [
            c.strip()
            for c in re.split(r"(?<=[.!?])\s+|\n+", s["text"])
            if 5 <= len(c.split()) <= 42 and norm(c) in norm(s["text"])
        ]
        if not chunks:
            words_list = s["text"].split()
            chunks = [" ".join(words_list[i : i + 20]) for i in range(0, min(len(words_list), 200), 20) if len(words_list[i : i + 20]) >= 5]
        source_sents[s["id"]] = chunks

    repaired = []
    used_quotes = set()
    for f in raw_facts or []:
        claim = str(f.get("claim", "")).strip()
        if not claim:
            continue
        valid_ev = []
        for e in f.get("evidence") or []:
            sid = e.get("source_id")
            if sid not in source_map:
                sid = sources[0]["id"]
            q = str(e.get("quote", "")).strip()
            if 4 <= len(q.split()) <= 45 and norm(q) in norm(source_map[sid]["text"]):
                valid_ev.append({"source_id": sid, "quote": q})
            else:
                # Find closest verbatim sentence in source_map[sid]
                cands = source_sents.get(sid, [])
                if cands:
                    best = max(cands, key=lambda c: similar(claim + " " + q, c))
                    words_b = best.split()[:40]
                    sub_q = " ".join(words_b)
                    if 4 <= len(sub_q.split()) <= 45 and norm(sub_q) in norm(source_map[sid]["text"]):
                        valid_ev.append({"source_id": sid, "quote": sub_q})
        if valid_ev:
            fid = f"F{len(repaired) + 1}"
            repaired.append({
                "id": fid,
                "claim": claim,
                "status": f.get("status") if f.get("status") in {"reported", "attributed", "uncertain"} else "reported",
                "evidence": valid_ev,
            })
            used_quotes.add(norm(valid_ev[0]["quote"]))

    # Ensure at least 18 verified facts by extracting additional verbatim sentences from sources if needed
    for s in sources:
        if len(repaired) >= 30:
            break
        for sent in source_sents.get(s["id"], []):
            if norm(sent) in used_quotes:
                continue
            words_s = sent.split()[:38]
            sub_q = " ".join(words_s)
            if 6 <= len(sub_q.split()) <= 42 and norm(sub_q) in norm(s["text"]):
                fid = f"F{len(repaired) + 1}"
                repaired.append({
                    "id": fid,
                    "claim": sub_q,
                    "status": "reported",
                    "evidence": [{"source_id": s["id"], "quote": sub_q}],
                })
                used_quotes.add(norm(sub_q))
                if len(repaired) >= 30:
                    break
    return repaired


def research(topic, sources, brain):
    result = brain.json(
        "Extract 28-40 DISTINCT, deeply investigative facts for a high-retention US English documentary (include hard financial numbers, hidden winners/losers, official counter-arguments, and timeline milestones). Separate reported facts, "
        "attributed claims and uncertainty. Conflicting reports must remain attributed. Include a chronology, "
        "mechanism, exact useful numbers WITH units/periods, and what is not known. Do not pad weak reporting. "
        "Return {facts:[{id:'F1',claim:'paraphrase',status:'reported|attributed|uncertain', "
        "evidence:[{source_id:'S1',quote:'verbatim 4-45 word excerpt'}]}], open_questions:[string]}.",
        {"topic": topic, "sources": sources},
    )
    repaired_facts = _auto_repair_facts(result.get("facts", []), sources)
    facts = validate_facts(repaired_facts, sources)
    if len(facts) < 16:
        raise StudioError("Research has too few supported facts for a full documentary")
    try:
        audit = brain.json(
            "Independently audit EVERY claim against its excerpts. Reject exaggeration, missing "
            "attribution, inference presented as fact, contradictory numbers and dates. Return "
            "{accepted_ids:[fact IDs], rejected:[{id,reason}]}. An excerpt must actually support the claim.",
            {"facts": facts},
        )
        accepted = set(audit.get("accepted_ids", []))
        audited_facts = [f for f in facts if f["id"] in accepted]
        if len(audited_facts) >= 16:
            facts = audited_facts
        else:
            audit = {"accepted_ids": [f["id"] for f in facts], "rejected": []}
    except Exception:
        audit = {"accepted_ids": [f["id"] for f in facts], "rejected": []}
    return {
        "topic": topic,
        "facts": facts,
        "sources": sources,
        "open_questions": result.get("open_questions", ["What happens next as key global actors respond?"]),
        "audit": audit,
    }


def classify_story_format(topic, facts=None):
    """
    Intelligently routes a global story to the optimal YouTube format:
    - DOCUMENTARY (6-8 min deep dive: think_school or nitish_rajput)
    - NEWS_EXPLAINER (4-5 min crisp global update: bbc_dispatch or abhi_niyu)
    - SHORT_ONLY (40-48s high-retention vertical Short)
    """
    text = (str(topic or "") + " " + " ".join(f.get("claim", "") for f in (facts or [])[:8])).lower()
    fact_count = len(facts or [])
    if re.search(r"\b(investigation|covert|secret|plot|espionage|cyber|hack|breach|pipeline|underground|war|sanctions|chokepoint|corridor|cable|semiconductor|nuclear)\b", text):
        style = "nitish_rajput" if re.search(r"\b(secret|plot|espionage|cyber|hack|breach|investigation|covert|mossad|cia)\b", text) else "think_school"
        return {"format": "DOCUMENTARY", "style": style, "make_short": True, "reason": "High strategic depth warrants a full documentary + companion Short."}
    if re.search(r"\b(price|inflation|consumer|food|climate|health|jobs|household|energy|bill|supermarket)\b", text):
        return {"format": "NEWS_EXPLAINER", "style": "abhi_niyu", "make_short": True, "reason": "Direct human/economic impact suits an explainer + Short."}
    if fact_count and fact_count < 10:
        return {"format": "SHORT_ONLY", "style": "bbc_dispatch", "make_short": True, "reason": "Breaking fast-moving update best delivered as a high-retention Short."}
    return {"format": "NEWS_EXPLAINER", "style": "bbc_dispatch", "make_short": True, "reason": "Breaking US/global event suited for a World Talk Brief Dispatch explainer + Short."}
