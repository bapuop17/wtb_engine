import base64
import html
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from .common import ROOT, StudioError, digest, load_json, save_json


def description(plan,dossier,beats,assets,credits_url,linked_long=None,cfg=None):
    from .wtb_brand import channel
    import re as _re
    ch=channel(cfg)
    summary=str(plan.get("summary") or plan.get("title") or "").strip()
    head=[summary,""]
    if linked_long:
        head += ["Watch the full video: "+linked_long,""]
    chapters=[]
    elapsed=0
    seen=set()
    for b in beats:
        chap=str(b.get("chapter") or "").strip()
        if chap and chap not in seen:
            seconds=int(elapsed);chapters.append(f"{seconds//60:02}:{seconds%60:02} {chap}")
            seen.add(chap)
        elapsed+=float(b.get("duration") or 0.0)
    # V162 YouTube Anti-Spam: clean plain-text source attributions (no repetitive external URLs or sub_confirmation bait)
    source_lines=[]
    seen_src=set()
    for s in (dossier or {}).get("sources") or []:
        st=str(s.get("title") or s.get("publisher") or "").strip()
        if st and st.lower() not in seen_src:
            seen_src.add(st.lower())
            source_lines.append("- "+st[:120])
        if len(source_lines)>=4:
            break
    extra_tags=[]
    for t in (plan.get("tags") or [])[:4]:
        clean="".join(_re.findall(r"[A-Za-z0-9]+", str(t)))
        if clean and clean.lower() not in {"worldtalkbrief","explained","worldnews","bbc","reuters","cnn"}:
            extra_tags.append("#"+clean)
    hashtags=" ".join((["#WorldTalkBrief"]+extra_tags[:2])[:3])
    lines=list(head)
    if len(chapters)>=2:
        lines += ["Chapters:"]+chapters+[""]
    if source_lines:
        lines += ["Sources & Reporting:"]+source_lines+[""]
    lines += [f"{ch['name']} — {ch['tagline']}", "", hashtags]
    text="\n".join(lines).strip()
    if len(text)>4900:text=text[:4900]
    return text


def credits_page(plan,dossier,assets,slug,video_id=None,music_credit=""):
    path=ROOT/"docs"/"articles"/(slug+".html")
    e=html.escape
    sources="".join(f'<li><a href="{e(s["url"],quote=True)}">{e(s["title"])}</a> — {e(s["published"])}</li>' for s in dossier["sources"])
    unique={a.get("url", f"asset-{i}"):a for i,a in enumerate(assets)}
    credits="".join(f'<li><a href="{e(str(a.get("page_url", a.get("url", ""))),quote=True)}">{e(str(a.get("caption","Context visual"))[:180])}</a><br>'
        f'{e(str(a.get("creator","World Talk Brief")))} · <a href="{e(str(a.get("license_url","")),quote=True)}">{e(str(a.get("license","Editorial")))}</a>'
        f'<br>Changes: {e(str(a.get("changes","1080p broadcast formatting")))}. Context label: {e(str(a.get("label","CONTEXT")))}.</li>' for a in unique.values())
    paragraphs="".join(f'<p>{e(b["narration"])}</p>' for b in plan["beats"])
    video=f'<p><a href="https://youtu.be/{e(video_id,quote=True)}">Watch on YouTube</a></p>' if video_id else "<p>Production credits; video publication pending.</p>"
    page=f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(plan['title'])} — World Talk Brief</title><style>body{{background:#0c131e;color:#f2efe4;font:18px/1.65 system-ui;max-width:900px;margin:60px auto;padding:24px}}a{{color:#5fd3c8}}h1{{line-height:1.15}}li{{margin:24px 0}}small{{color:#97a7b6}}</style>
<small>WORLD TALK BRIEF / SOURCES & MEDIA CREDITS</small><h1>{e(plan['title'])}</h1>{video}
<p>{e(plan['summary'])}</p><h2>Research sources</h2><ol>{sources}</ol><h2>Media credits</h2><ul>{credits}</ul>
<p>{e(music_credit)}</p><p>Archive and stock material illustrates context. Synthesized narration; original explanatory graphics.
Automated checks are not independent journalistic verification. Source descriptions and sampled image frames are checked; authenticity is not guaranteed.</p>
<h2>Narration</h2>{paragraphs}</html>'''
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(page,encoding="utf-8")
    repo=os.getenv("GITHUB_REPOSITORY","bapuop17/wtb_engine").split("/")
    return f"https://{repo[0]}.github.io/{repo[-1]}/articles/{slug}.html"


def upload(video,thumbnail,title,desc,tags,cfg,qc,key,state):
    if qc.get("passed") is not True:raise StudioError("Publication requires a passing QC report")
    if not os.getenv("YOUTUBE_TOKEN_JSON_B64"):raise StudioError("YOUTUBE_TOKEN_JSON_B64 secret missing")
    receipts=state.setdefault("uploads",{})
    if receipts.get(key,{}).get("video_id"):return receipts[key]["video_id"]
    if receipts.get(key,{}).get("status")=="uploading":
        raise StudioError("A previous upload has an ambiguous result. Check YouTube before clearing its pending receipt")
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    info=json.loads(base64.b64decode(os.environ["YOUTUBE_TOKEN_JSON_B64"]))
    creds=Credentials.from_authorized_user_info(info)
    if creds.expired and creds.refresh_token:creds.refresh(Request())
    yt=build("youtube","v3",credentials=creds,cache_discovery=False)
    if os.getenv("YOUTUBE_CHANNEL_ID"):
        channel=yt.channels().list(part="id",mine=True).execute().get("items",[])
        if not any(c["id"]==os.environ["YOUTUBE_CHANNEL_ID"] for c in channel):raise StudioError("OAuth token belongs to a different channel")
    if cfg["privacy"] not in {"private","unlisted","public"}:raise StudioError("Invalid privacy setting")
    body={"snippet":{"title":title[:100],"description":desc,"tags":tags[:10],"categoryId":"25",
                     "defaultLanguage":"en-US","defaultAudioLanguage":"en-US"},
          "status":{"privacyStatus":cfg["privacy"],"selfDeclaredMadeForKids":False,
                    "containsSyntheticMedia":bool(cfg["contains_synthetic_media"])}}
    receipts[key]={"status":"uploading","title":title,"started_utc":datetime.now(timezone.utc).isoformat()}
    save_json(ROOT/"studio_history.json",state)
    # One channel/token; never rotate credentials to bypass quota or upload limits.
    req=yt.videos().insert(part="snippet,status",body=body,
        media_body=MediaFileUpload(str(video),chunksize=8*1024*1024,resumable=True,mimetype="video/mp4"))
    response=None
    while response is None:
        _,response=req.next_chunk(num_retries=3)
    video_id=response["id"]
    receipts[key]={"status":"uploaded","video_id":video_id,"title":title,"uploaded_utc":datetime.now(timezone.utc).isoformat()}
    save_json(ROOT/"studio_history.json",state)
    if thumbnail:
        try:
            yt.thumbnails().set(videoId=video_id,media_body=MediaFileUpload(str(thumbnail),mimetype="image/jpeg")).execute()
        except Exception:
            receipts[key]["thumbnail_warning"]="Video uploaded; thumbnail update failed. Set it in YouTube Studio."
            save_json(ROOT/"studio_history.json",state)
    return video_id


def _youtube_client():
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    info=json.loads(base64.b64decode(os.environ["YOUTUBE_TOKEN_JSON_B64"]))
    creds=Credentials.from_authorized_user_info(info)
    if creds.expired and creds.refresh_token:creds.refresh(Request())
    return build("youtube","v3",credentials=creds,cache_discovery=False)


def upload_captions(video_id,srt_path,language="en-US",name="English (US)"):
    """V110: attach the exact narration subtitles (better accessibility + search). Needs a token with the
    youtube.force-ssl scope; with an upload-only token YouTube answers 403 and the caller just logs a warning."""
    srt_path=Path(srt_path)
    if not video_id or not srt_path.is_file() or srt_path.stat().st_size<20:return None
    if not os.getenv("YOUTUBE_TOKEN_JSON_B64"):return None
    from googleapiclient.http import MediaFileUpload
    yt=_youtube_client()
    body={"snippet":{"videoId":video_id,"language":language,"name":name,"isDraft":False}}
    res=yt.captions().insert(part="snippet",body=body,
        media_body=MediaFileUpload(str(srt_path),mimetype="application/octet-stream",resumable=False)).execute()
    return res.get("id")


PLAYLIST_TITLES = {
    "world_breaking_top": "World Breaking News & Deep Dives | World Talk Brief",
    "global_economy_money": "Global Economy, Markets & Money | World Talk Brief",
    "tech_ai_viral": "Global AI, Big Tech & Cyber Investigations | World Talk Brief",
    "world_trending_now": "Trending Global Stories Explained | World Talk Brief",
    "world_geopolitics_power": "World Geopolitics & Global Power | World Talk Brief",
    "science_future_viral": "Science, Space & Future Breakthroughs | World Talk Brief",
    "us_trending_now": "World Breaking News & Deep Dives | World Talk Brief",
    "us_economy_money": "Global Economy, Markets & Money | World Talk Brief",
    "us_geopolitics_power": "World Geopolitics & Global Power | World Talk Brief",
}


def add_to_category_playlist(video_id, category_key, state):
    """V116: Auto-add uploaded long-form video to its topic playlist to boost binge session watch time."""
    if not video_id or not os.getenv("YOUTUBE_TOKEN_JSON_B64"):
        return None
    pl_title = PLAYLIST_TITLES.get(category_key or "", "Deep Dive Documentaries | World Talk Brief")
    pl_cache = state.setdefault("playlists", {})
    pl_id = pl_cache.get(pl_title)
    yt = _youtube_client()
    if not pl_id:
        existing = yt.playlists().list(part="id,snippet", mine=True, maxResults=50).execute().get("items", [])
        for item in existing:
            if (item.get("snippet") or {}).get("title", "").strip().lower() == pl_title.lower():
                pl_id = item["id"]
                break
        if not pl_id:
            created = yt.playlists().insert(
                part="snippet,status",
                body={
                    "snippet": {"title": pl_title, "description": f"{pl_title} — curated episodes from World Talk Brief.", "defaultLanguage": "en-US"},
                    "status": {"privacyStatus": "public"},
                },
            ).execute()
            pl_id = created.get("id")
        if pl_id:
            pl_cache[pl_title] = pl_id
            save_json(ROOT / "studio_history.json", state)
    if not pl_id:
        return None
    yt.playlistItems().insert(
        part="snippet",
        body={"snippet": {"playlistId": pl_id, "resourceId": {"kind": "youtube#video", "videoId": video_id}}},
    ).execute()
    return pl_id


def post_engaging_comment(video_id, plan, dossier):
    """V116: Post a sharp, topic-specific first discussion question to spark viewer comments & satisfaction signals."""
    if not video_id or not os.getenv("YOUTUBE_TOKEN_JSON_B64"):
        return None
    open_qs = [str(q).strip() for q in (dossier.get("open_questions") or []) if str(q).strip()]
    q = open_qs[0] if open_qs else f"What is your take on {plan.get('title', 'this story')}?"
    if not q.endswith("?"):
        q = q.rstrip(".") + "?"
    text = f"{q}\n\nDrop your take below — we read every comment."
    yt = _youtube_client()
    res = yt.commentThreads().insert(
        part="snippet",
        body={"snippet": {"videoId": video_id, "topLevelComment": {"snippet": {"textOriginal": text}}}},
    ).execute()
    return res.get("id")
