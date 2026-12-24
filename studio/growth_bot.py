"""WTB Studio V118: 24/7 Autonomous YouTube Channel Growth & Optimization Bot (100% Official YouTube Data API v3).

Runs on GitHub Actions every 6 hours alongside video production:
1. 24-96h Dead-Video Title, SEO & Tag Rescuer: Finds recent videos stuck under 50 views and upgrades
   their title (under 58 chars, sharper US curiosity hook) + tags so YouTube re-tests them in Browse/Search.
2. 24/7 Viewer Comment Auto-Responder: Replies naturally to real viewer comments on your own videos to spark
   conversations, trigger returning-viewer notifications, and boost engagement signals.
3. High-Velocity Short -> Long-Form Traffic Funnel: When any Short crosses 150+ views, automatically posts
   an engaging discussion + full-documentary pointer comment to funnel viral Shorts viewers to Long-Form!
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from .common import ROOT, Budget, load_json, save_json
from .brain import Brain
from .publish import _youtube_client


STATE_PATH = ROOT / "growth_bot_state.json"


def _parse_iso(ts: str):
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except Exception:
        return None


def _get_channel_and_uploads_playlist(yt):
    res = yt.channels().list(part="id,contentDetails,snippet", mine=True).execute()
    items = res.get("items") or []
    if not items:
        return None, None
    ch = items[0]
    ch_id = ch["id"]
    uploads_pl = (ch.get("contentDetails") or {}).get("relatedPlaylists", {}).get("uploads")
    return ch_id, uploads_pl


def fetch_recent_videos(yt, uploads_pl, max_videos=40):
    """Fetch recent channel videos with snippet + live view/like/comment statistics."""
    if not uploads_pl:
        return []
    pl_items = yt.playlistItems().list(
        part="contentDetails", playlistId=uploads_pl, maxResults=min(50, max_videos)
    ).execute().get("items", [])
    vids = [it["contentDetails"]["videoId"] for it in pl_items if it.get("contentDetails", {}).get("videoId")]
    if not vids:
        return []
    details = []
    for i in range(0, len(vids), 50):
        chunk = vids[i:i + 50]
        resp = yt.videos().list(part="snippet,statistics,contentDetails", id=",".join(chunk)).execute()
        for item in resp.get("items", []):
            sn = item.get("snippet") or {}
            st = item.get("statistics") or {}
            details.append({
                "id": item["id"],
                "title": sn.get("title", ""),
                "description": sn.get("description", ""),
                "tags": sn.get("tags") or [],
                "categoryId": sn.get("categoryId", "25"),
                "published_at": sn.get("publishedAt", ""),
                "views": int(st.get("viewCount", 0) or 0),
                "likes": int(st.get("likeCount", 0) or 0),
                "comments": int(st.get("commentCount", 0) or 0),
                "is_short": "#shorts" in sn.get("title", "").lower(),
            })
    return details


def rescue_underperforming_videos(yt, brain, videos, state, max_rescues=2):
    """Refresh title & SEO tags on up to 2 recent (24-96h old) videos stuck below 50 views."""
    rescued = state.setdefault("rescued_videos", {})
    now = datetime.now(timezone.utc)
    actions = []
    for v in videos:
        if len(actions) >= max_rescues:
            break
        vid = v["id"]
        if vid in rescued:
            continue
        if v["views"] >= 50:
            continue
        pub_dt = _parse_iso(v["published_at"])
        if not pub_dt:
            continue
        age_h = (now - pub_dt).total_seconds() / 3600.0
        if not (24.0 <= age_h <= 96.0):
            continue
        try:
            prompt = (
                "You are a United States YouTube CTR & Title Strategist. This video has been live for over 24 hours "
                "with very low views. Rewrite its title to dramatically boost US audience curiosity & clicks.\n"
                "RULES:\n"
                "1. Title MUST be UNDER 58 characters (mobile-safe, never truncated), natural case (no ALL CAPS spam).\n"
                "2. Put the most shocking/curious hook words FIRST. Keep it 100% accurate to the original topic.\n"
                "3. Keep '#Shorts' at the end ONLY if is_short is true.\n"
                "4. Also return 8 high-search US YouTube tags.\n"
                "Return JSON: {new_title: string, new_tags: [string], reason: string}."
            )
            res = brain.json(prompt, {
                "old_title": v["title"],
                "description_preview": v["description"][:400],
                "is_short": v["is_short"],
                "views": v["views"],
            })
            new_title = str(res.get("new_title") or "").strip()[:95]
            if not new_title or new_title.lower() == v["title"].lower():
                continue
            if v["is_short"] and "#shorts" not in new_title.lower():
                new_title = new_title[:88].rstrip() + " #Shorts"
            new_tags = [str(t).strip() for t in (res.get("new_tags") or v["tags"]) if str(t).strip()][:10]
            yt.videos().update(
                part="snippet",
                body={
                    "id": vid,
                    "snippet": {
                        "title": new_title,
                        "description": v["description"],
                        "tags": new_tags,
                        "categoryId": v["categoryId"] or "25",
                        "defaultLanguage": "en-US",
                        "defaultAudioLanguage": "en-US",
                    },
                },
            ).execute()
            rescued[vid] = {
                "old_title": v["title"],
                "new_title": new_title,
                "views_before": v["views"],
                "rescued_utc": now.isoformat(),
            }
            actions.append(rescued[vid])
        except Exception as exc:
            print(f"Title rescue skipped for {vid}: {exc}", flush=True)
    return actions


def boost_viral_shorts_to_long(yt, videos, state, min_views=150, max_posts=3):
    """When a Short crosses 150+ views, post an engaging pointer comment directing viewers to the full documentary."""
    boosted = state.setdefault("boosted_shorts", {})
    actions = []
    for v in videos:
        if len(actions) >= max_posts:
            break
        if not v["is_short"] or v["views"] < min_views:
            continue
        vid = v["id"]
        if vid in boosted:
            continue
        m = re.search(r"https://youtu\.be/([A-Za-z0-9_-]{8,15})", v["description"])
        if not m:
            continue
        long_url = m.group(0)
        clean_title = re.sub(r"\s*#shorts\b", "", v["title"], flags=re.I).strip()
        comment_text = (
            f"Want the full deep-dive breakdown on \"{clean_title}\"? "
            f"Watch the complete 8-minute investigation on our channel: {long_url}\n\n"
            "What do you think happens next? Drop your take below!"
        )
        try:
            yt.commentThreads().insert(
                part="snippet",
                body={"snippet": {"videoId": vid, "topLevelComment": {"snippet": {"textOriginal": comment_text}}}},
            ).execute()
            boosted[vid] = {
                "title": v["title"],
                "views": v["views"],
                "long_url": long_url,
                "boosted_utc": datetime.now(timezone.utc).isoformat(),
            }
            actions.append(boosted[vid])
        except Exception as exc:
            print(f"Short funnel boost skipped for {vid}: {exc}", flush=True)
    return actions


def reply_to_viewer_comments(yt, brain, channel_id, state, max_replies=5):
    """Reply naturally to unanswered real viewer comments on your channel's own videos."""
    replied = state.setdefault("replied_comments", {})
    actions = []
    if not channel_id:
        return actions
    try:
        threads = yt.commentThreads().list(
            part="snippet,replies",
            allThreadsRelatedToChannelId=channel_id,
            maxResults=25,
            order="time",
        ).execute().get("items", [])
    except Exception as exc:
        print(f"Comment polling skipped: {exc}", flush=True)
        return actions

    for th in threads:
        if len(actions) >= max_replies:
            break
        top = (th.get("snippet") or {}).get("topLevelComment") or {}
        top_id = top.get("id")
        top_sn = top.get("snippet") or {}
        author_ch = (top_sn.get("authorChannelId") or {}).get("value", "")
        text = str(top_sn.get("textOriginal") or "").strip()
        if not top_id or not text or top_id in replied:
            continue
        if author_ch == channel_id:
            continue
        existing_replies = (th.get("replies") or {}).get("comments") or []
        if any(((r.get("snippet") or {}).get("authorChannelId") or {}).get("value") == channel_id for r in existing_replies):
            replied[top_id] = "already_replied"
            continue
        try:
            res = brain.json(
                "Write ONE short, warm, smart YouTube channel reply (1-2 sentences, max 180 chars) to this viewer comment "
                "on World Talk Brief. Be conversational, never robotic, never spammy, no links, and optionally ask a brief "
                "follow-up question to keep the discussion going. Return JSON: {reply: string}.",
                {"viewer_comment": text[:350]},
            )
            reply_text = str(res.get("reply") or "").strip()[:240]
            if len(reply_text) < 4:
                continue
            yt.comments().insert(
                part="snippet",
                body={"snippet": {"parentId": top_id, "textOriginal": reply_text}},
            ).execute()
            replied[top_id] = {"comment": text[:100], "reply": reply_text, "utc": datetime.now(timezone.utc).isoformat()}
            actions.append(replied[top_id])
        except Exception as exc:
            print(f"Comment reply skipped for {top_id}: {exc}", flush=True)
    return actions


def run_growth_cycle():
    if not os.getenv("YOUTUBE_TOKEN_JSON_B64"):
        print("YOUTUBE_TOKEN_JSON_B64 missing; skipping growth cycle.", flush=True)
        return {"status": "skipped", "reason": "missing_token"}

    state = load_json(STATE_PATH, {"rescued_videos": {}, "replied_comments": {}, "boosted_shorts": {}})
    yt = _youtube_client()
    ch_id, uploads_pl = _get_channel_and_uploads_playlist(yt)
    if not ch_id:
        print("Could not resolve authenticated YouTube channel.", flush=True)
        return {"status": "skipped", "reason": "no_channel"}

    videos = fetch_recent_videos(yt, uploads_pl, max_videos=40)
    short_boosts = boost_viral_shorts_to_long(yt, videos, state, min_views=150, max_posts=3)

    cfg = load_json(ROOT / "studio_config.json", {"llm_provider": "auto", "llm_model": ""})
    rescues, replies = [], []
    try:
        brain = Brain(cfg, Budget(20, 10))
        rescues = rescue_underperforming_videos(yt, brain, videos, state, max_rescues=2)
        replies = reply_to_viewer_comments(yt, brain, ch_id, state, max_replies=5)
    except Exception as exc:
        print(f"LLM-assisted optimization skipped: {exc}", flush=True)

    state["last_run_utc"] = datetime.now(timezone.utc).isoformat()
    save_json(STATE_PATH, state)

    summary = {
        "status": "completed",
        "videos_checked": len(videos),
        "titles_rescued": len(rescues),
        "comments_replied": len(replies),
        "viral_shorts_funneled": len(short_boosts),
    }
    print("Growth Cycle Complete:", json.dumps(summary, indent=2), flush=True)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("\n### WTB 24/7 Growth Optimizer Summary\n")
            f.write(f"- **Videos Checked:** {len(videos)}\n")
            f.write(f"- **Underperforming Titles Rescued:** {len(rescues)}\n")
            f.write(f"- **Viewer Comments Replied:** {len(replies)}\n")
            f.write(f"- **Viral Shorts Funneled to Long-Form:** {len(short_boosts)}\n")
    return summary


if __name__ == "__main__":
    run_growth_cycle()
