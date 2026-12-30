import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from .common import StudioError, ffmpeg, run_ff, save_json
from .voice import inspect_audio


def _inspect_video_via_ffmpeg(path):
    """Fallback stream inspector using ffmpeg -i when ffprobe binary is unavailable."""
    ff = ffmpeg()
    result = subprocess.run([ff, "-hide_banner", "-i", str(path)], capture_output=True, text=True, timeout=45)
    log = result.stderr or ""
    dm = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", log)
    if not dm:
        raise StudioError("ffprobe is required for publication checks; install FFmpeg")
    dur = int(dm.group(1)) * 3600 + int(dm.group(2)) * 60 + float(dm.group(3))
    streams = []
    for line in log.splitlines():
        if "Video:" in line:
            res_m = re.search(r"(\d{3,5})x(\d{3,5})", line)
            fps_m = re.search(r"(\d+(?:\.\d+)?)\s*(?:fps|tbr)", line)
            if res_m:
                fps_val = float(fps_m.group(1)) if fps_m else 0.0
                streams.append({
                    "codec_type": "video",
                    "width": int(res_m.group(1)),
                    "height": int(res_m.group(2)),
                    "avg_frame_rate": f"{int(round(fps_val * 1000))}/1000" if fps_val > 0 else "0/1",
                    "duration": str(dur),
                })
        elif "Audio:" in line:
            streams.append({
                "codec_type": "audio",
                "duration": str(dur),
            })
    if not streams:
        raise StudioError("ffmpeg could not inspect the final video")
    return {"streams": streams, "format": {"duration": str(dur)}}


def inspect_video(path):
    probe = os.getenv("FFPROBE_BINARY") or shutil.which("ffprobe")
    if not probe:
        return _inspect_video_via_ffmpeg(path)
    result = subprocess.run([probe,"-v","error","-show_streams","-show_format","-of","json",str(path)],
                            capture_output=True,text=True,timeout=45)
    if result.returncode:
        raise StudioError("ffprobe could not inspect the final video")
    return json.loads(result.stdout)


def visual_gate(beats,cfg):
    # Channel end card / Shorts CTA are branding, not story visuals: keep them out of the media ratios.
    beats=[b for b in beats if not (b.get("is_outro") or b.get("is_cta"))] or beats
    total=sum(b["duration"] for b in beats)
    if total<=0:raise StudioError("No storyboard duration")
    media=sum(b["duration"] for b in beats if b.get("asset")) / total
    videos=sum(b["duration"] for b in beats if b.get("asset",{}).get("kind")=="footage") / total
    fallbacks=sum(b["duration"] for b in beats if b.get("fallback")) / total
    issues=[]
    if media<cfg["minimum_real_media_ratio"]:issues.append("Too little relevant real media")
    if videos<cfg["minimum_real_video_ratio"]:issues.append("Too little real video footage")
    if fallbacks>cfg["max_evidence_fallback_ratio"]:issues.append("Too many unavailable-media fallbacks")
    if any(b.get("asset") and not b["asset"].get("license") for b in beats):issues.append("Missing media rights record")
    return {"passed":not issues,"issues":issues,"real_media_ratio":round(media,3),
            "real_video_ratio":round(videos,3),"fallback_ratio":round(fallbacks,3)}


def check_video(path,beats,cfg,report_path,short=False):
    report={"passed":False,"file":Path(path).name,"issues":[],"checks":{}}
    try:
        probe=inspect_video(path)
        videos=[s for s in probe["streams"] if s["codec_type"]=="video"]
        audios=[s for s in probe["streams"] if s["codec_type"]=="audio"]
        if len(videos)!=1 or not audios:raise StudioError("Video/audio stream missing")
        v,a=videos[0],audios[0]
        width,height=(1080,1920) if short else (cfg["width"],cfg["height"])
        if (v["width"],v["height"])!=(width,height):raise StudioError("Incorrect output dimensions")
        num,den=map(float,v.get("avg_frame_rate","0/1").split("/"))
        if den==0 or abs(num/den-cfg["fps"])>.1:raise StudioError("Incorrect output frame rate")
        dur=float(v.get("duration",probe["format"]["duration"]))
        adur=float(a.get("duration",0))
        if abs(dur-adur)>1.5:raise StudioError(f"Audio/video duration mismatch ({dur:.2f}s vs {adur:.2f}s)")
        if dur<(25 if short else cfg["minimum_long_seconds"]) or (short and dur>65):
            raise StudioError(f"Output duration ({dur:.1f}s) outside publishing limits")
        if abs(dur-sum(b["duration"] for b in beats))>3.5:raise StudioError("Final duration differs from storyboard")
        # Decode the entire output; checking only file existence cannot detect corrupt clips.
        run_ff(["-v","error","-xerror","-i",path,"-f","null","-"],timeout=1800)
        decoded=Path(path).with_suffix(".qc.wav")
        try:
            run_ff(["-i",path,"-vn","-ar","16000","-ac","1","-c:a","pcm_s16le",decoded])
            inspect_audio(decoded)
        finally:
            decoded.unlink(missing_ok=True)
        result=run_ff(["-i",path,"-vf","blackdetect=d=0.4:pix_th=0.035:pic_th=0.98",
                       "-af","silencedetect=noise=-48dB:d=4","-f","null","-"],timeout=1800)
        log=result.stderr.decode(errors="replace")
        if "black_start:" in log:raise StudioError("Sustained black frames detected")
        if "silence_start:" in log:raise StudioError("Long silent gap detected")
        report["checks"].update(width=width,height=height,duration=dur,full_decode=True,audio_present=True)
        if not short:
            report["checks"]["visuals"]=visual_gate(beats,cfg)
            report["issues"]+=report["checks"]["visuals"]["issues"]
        report["passed"]=not report["issues"]
    except Exception as e:
        report["issues"].append(str(e))
    save_json(report_path,report)
    return report
