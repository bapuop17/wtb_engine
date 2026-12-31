"""V146 Real CC0 Cinema Documentary & Shorts Audio Engine:
Studio-Recorded CC0 1.0 BGM (Multi-Act Crossfaded Score), 20 Real CC0 Studio SFX,
Strategic Silence Drops, Sidechain Ducking & EBU R128 Mastering."""
import math
import subprocess
import wave
from pathlib import Path
import numpy as np
from .common import run_ff

SR = 48000
_AUDIO_ROOT = Path(__file__).resolve().parent.parent / "assets" / "audio"
_AUDIO_CACHE: dict[str, np.ndarray] = {}

# Real CC0 1.0 Studio-Recorded SFX mapping (with automatic variation lists)
CC0_SFX_MAP = {
    "whoosh": ["whoosh_main.mp3", "whoosh_fast.mp3", "whoosh_big.mp3"],
    "whoosh_fast": ["whoosh_fast.mp3", "whoosh_main.mp3"],
    "impact_boom": ["impact_deep.mp3", "braam.mp3", "impact_boom.mp3"],
    "braam": ["braam.mp3", "impact_deep.mp3"],
    "riser": ["riser_tension.mp3", "riser_fast.mp3", "riser_strings.mp3"],
    "riser_strings": ["riser_strings.mp3", "riser_tension.mp3"],
    "camera_click": ["camera_click.mp3", "camera_snap.mp3"],
    "paper_rustle": ["paper_flip.mp3", "paper_rustle.mp3", "paper_tear.mp3"],
    "marker_scratch": ["marker_swipe.mp3"],
    "highlighter": ["marker_swipe.mp3"],
    "teletype_tick": ["teletype_tick.mp3", "data_tick.mp3"],
    "typewriter_ding": ["typewriter_ding.mp3", "teletype_tick.mp3"],
    "data_tick": ["data_tick.mp3", "teletype_tick.mp3"],
    "radar_ping": ["radar_ping.mp3"],
    "glitch": ["glitch.mp3"],
}

# Real CC0 1.0 Studio-Recorded BGM tracks per documentary mood / act
CC0_BGM_FILES = {
    "conflict": "conflict_dark.mp3",
    "investigation": "investigation_pulse.mp3",
    "history": "history_piano.mp3",
    "briefing": "briefing_arp.mp3",
    "story": "story_ambient.mp3",
    "shorts": "shorts_dramatic.mp3",
}


def _load_audio_clip(path: Path, target_rms: float | None = None, target_peak: float | None = None) -> np.ndarray | None:
    """Decodes an MP3/WAV asset into a cached 48kHz stereo float32 numpy array via FFmpeg."""
    p = Path(path)
    if not p.exists():
        return None
    cache_key = f"{p.resolve()}|{target_rms}|{target_peak}"
    if cache_key in _AUDIO_CACHE:
        return _AUDIO_CACHE[cache_key]
    try:
        res = subprocess.run(
            [
                "ffmpeg", "-v", "error", "-i", str(p),
                "-f", "f32le", "-acodec", "pcm_f32le",
                "-ar", str(SR), "-ac", "2", "-",
            ],
            capture_output=True,
            timeout=30,
        )
        if res.returncode != 0 or len(res.stdout) < 32:
            return None
        arr = np.frombuffer(res.stdout, dtype="<f4").copy()
        if len(arr) < 2:
            return None
        if len(arr) % 2 == 1:
            arr = arr[:-1]
        stereo = arr.reshape(-1, 2)
        if target_rms is not None:
            rms = float(np.sqrt(np.mean(stereo ** 2)) + 1e-8)
            stereo = stereo * (target_rms / rms)
            peak = float(np.max(np.abs(stereo)) + 1e-8)
            if peak > 0.92:
                stereo = stereo * (0.92 / peak)
        elif target_peak is not None:
            peak = float(np.max(np.abs(stereo)) + 1e-8)
            stereo = stereo * (target_peak / peak)
        _AUDIO_CACHE[cache_key] = stereo
        return stereo
    except Exception:
        return None


def _load_cc0_sfx(kind: str, variant_idx: int = 0, max_sec: float | None = None) -> np.ndarray | None:
    """Loads a real CC0 studio SFX clip for `kind`, or builds a layered real riser+boom."""
    sfx_dir = _AUDIO_ROOT / "sfx"
    if not sfx_dir.exists():
        return None

    if kind == "riser_boom":
        riser = _load_audio_clip(sfx_dir / "riser_tension.mp3", target_peak=0.72)
        hit = _load_audio_clip(sfx_dir / ("braam.mp3" if variant_idx % 2 == 1 else "impact_deep.mp3"), target_peak=0.90)
        if riser is not None and hit is not None:
            r_len = min(len(riser), int(0.95 * SR))
            h_len = min(len(hit), int(1.35 * SR))
            r_seg = riser[:r_len].copy()
            h_seg = hit[:h_len].copy()
            # Overlap hit right at the climax of the riser
            overlap = min(int(0.12 * SR), r_len, h_len)
            total = r_len + h_len - overlap
            out = np.zeros((total, 2), dtype=np.float32)
            out[:r_len] += r_seg
            out[r_len - overlap : r_len - overlap + h_len] += h_seg
            fade_n = min(int(0.18 * SR), len(out) // 3)
            if fade_n > 1:
                out[-fade_n:] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)[:, None]
            return np.clip(out, -0.95, 0.95)

    files = CC0_SFX_MAP.get(kind)
    if not files:
        return None
    chosen = files[abs(int(variant_idx)) % len(files)]
    clip = _load_audio_clip(sfx_dir / chosen, target_peak=0.86)
    if clip is None:
        for alt in files:
            clip = _load_audio_clip(sfx_dir / alt, target_peak=0.86)
            if clip is not None:
                break
    if clip is None:
        return None

    # Trim overly long SFX tails cleanly so cuts stay tight and punchy
    cap_sec = max_sec or (2.2 if kind in {"impact_boom", "braam", "riser", "riser_strings"} else 1.15)
    cap_n = int(cap_sec * SR)
    if len(clip) > cap_n:
        trimmed = clip[:cap_n].copy()
        fade_n = min(int(0.16 * SR), cap_n // 3)
        if fade_n > 1:
            trimmed[-fade_n:] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)[:, None]
        return trimmed
    return clip


def _loop_with_crossfade(clip: np.ndarray, target_n: int, xfade_sec: float = 1.8) -> np.ndarray:
    """Seamlessly loops a stereo BGM track to `target_n` samples using equal-power crossfades."""
    if len(clip) >= target_n:
        return clip[:target_n].copy()
    xf = min(int(xfade_sec * SR), len(clip) // 4)
    step = max(1, len(clip) - xf)
    out = np.zeros((target_n, 2), dtype=np.float32)
    pos = 0
    first = True
    while pos < target_n:
        seg_len = min(len(clip), target_n - pos)
        seg = clip[:seg_len].copy()
        if not first and xf > 0:
            fade_len = min(xf, seg_len)
            t_xf = np.linspace(0.0, 1.0, fade_len, dtype=np.float32)
            fade_in = np.sqrt(t_xf)[:, None]
            fade_out = np.sqrt(1.0 - t_xf)[:, None]
            out[pos : pos + fade_len] = out[pos : pos + fade_len] * fade_out + seg[:fade_len] * fade_in
            if seg_len > fade_len:
                out[pos + fade_len : pos + seg_len] += seg[fade_len:]
        else:
            out[pos : pos + seg_len] += seg
        first = False
        pos += step
    return out


def _build_cc0_bgm_bed(n: int, duration_sec: float, style: str, is_short: bool, mood: str | None = None) -> np.ndarray | None:
    """Builds a real studio-recorded CC0 1.0 documentary BGM bed with Multi-Act crossfading."""
    bgm_dir = _AUDIO_ROOT / "bgm"
    if not bgm_dir.exists():
        return None

    def load_bed(key: str) -> np.ndarray | None:
        fname = CC0_BGM_FILES.get(key)
        if not fname:
            return None
        return _load_audio_clip(bgm_dir / fname, target_rms=0.14)

    mood_norm = (mood or "").strip().lower()

    # Shorts: punchy, cohesive high-retention bed matched to story mood
    if is_short:
        order = (
            ["conflict", "shorts", "investigation"] if mood_norm == "conflict"
            else ["investigation", "shorts", "briefing"] if mood_norm in {"tech", "economy"}
            else ["history", "story", "shorts"] if mood_norm == "history"
            else ["shorts", "investigation", "conflict"]
        )
        for k in order:
            clip = load_bed(k)
            if clip is not None:
                return _loop_with_crossfade(clip, n, xfade_sec=1.5)
        return None

    # Long-form documentaries: True 4-Act Multi-Track Crossfading (Hook -> Investigation -> Climax -> Payoff)
    if duration_sec < 45.0:
        primary_key = (
            "conflict" if mood_norm == "conflict"
            else "history" if mood_norm == "history"
            else "briefing" if mood_norm == "briefing"
            else "investigation" if style in {"nitish_rajput", "bbc_dispatch"} or mood_norm in {"tech", "economy"}
            else "story"
        )
        clip = None
        for _k in (primary_key, "investigation", "conflict"):
            clip = load_bed(_k)
            if clip is not None:
                break
        return _loop_with_crossfade(clip, n, xfade_sec=1.8) if clip is not None else None

    act_keys = [
        (0.00, 0.16, "conflict" if mood_norm in {"conflict", ""} else "briefing"),
        (0.16, 0.64, "investigation" if mood_norm in {"tech", "economy", "conflict", ""} else "story"),
        (0.64, 0.87, "conflict" if mood_norm != "history" else "shorts"),
        (0.87, 1.00, "history" if mood_norm != "tech" else "story"),
    ]
    out = np.zeros((n, 2), dtype=np.float32)
    xf_n = min(int(2.4 * SR), n // 12)
    loaded_any = False

    for idx, (p0, p1, key) in enumerate(act_keys):
        clip = None
        for _k in (key, "investigation", "conflict"):
            clip = load_bed(_k)
            if clip is not None:
                break
        if clip is None:
            continue
        loaded_any = True
        s_i = int(p0 * n)
        e_i = min(n, int(p1 * n) + (xf_n if idx < len(act_keys) - 1 else 0))
        seg_n = max(1, e_i - s_i)
        seg = _loop_with_crossfade(clip, seg_n, xfade_sec=1.8)
        if idx > 0 and xf_n > 0:
            fi = min(xf_n, seg_n)
            seg[:fi] *= np.sqrt(np.linspace(0.0, 1.0, fi, dtype=np.float32))[:, None]
        if idx < len(act_keys) - 1 and xf_n > 0:
            fo = min(xf_n, seg_n)
            seg[-fo:] *= np.sqrt(np.linspace(1.0, 0.0, fo, dtype=np.float32))[:, None]
        out[s_i:e_i] += seg

    return out if loaded_any else None


def _write_stereo_wav(path, stereo_float):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(stereo_float, -0.96, 0.96)
    pcm = (clipped * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return path


def synthesize_sfx(kind, duration_sec=0.55):
    """Synthesizes crisp, broadcast-grade stereo sound effects (procedural fallback if CC0 asset missing)."""
    n = max(1, int(duration_sec * SR))
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(abs(hash(kind)) % 100000)

    if kind == "whoosh":
        noise = rng.standard_normal(n).astype(np.float32)
        env = np.sin(np.pi * (t / max(0.01, duration_sec))) ** 1.8
        kernel = np.ones(18, dtype=np.float32) / 18.0
        smooth = np.convolve(noise, kernel, mode="same")
        tone = 0.25 * np.sin(2 * np.pi * (120 + 260 * (t / max(0.01, duration_sec))) * t)
        sig = (smooth * 0.85 + tone) * env * 0.42
        pan_l = np.linspace(0.9, 0.3, n, dtype=np.float32)
        pan_r = np.linspace(0.3, 0.9, n, dtype=np.float32)
        return np.stack([sig * pan_l, sig * pan_r], axis=1)

    if kind in {"impact_boom", "braam"}:
        freq = 88.0 * np.exp(-t * 5.2) + 32.0
        phase = 2 * np.pi * np.cumsum(freq) / SR
        sub = np.sin(phase) * np.exp(-t * 3.8)
        punch = rng.standard_normal(n).astype(np.float32) * np.exp(-t * 42.0) * 0.35
        sig = (sub * 0.85 + punch) * 0.55
        return np.stack([sig, sig], axis=1)

    if kind == "riser":
        p = t / max(0.01, duration_sec)
        freq = 110.0 + 380.0 * (p ** 2)
        phase = 2 * np.pi * np.cumsum(freq) / SR
        sig = (np.sin(phase) + 0.35 * np.sin(2 * phase)) * (p ** 2.2) * np.exp(-np.maximum(0, p - 0.92) * 30.0) * 0.30
        return np.stack([sig, sig], axis=1)

    if kind == "camera_click":
        noise = rng.standard_normal(n).astype(np.float32)
        hi = noise - np.convolve(noise, np.ones(6, dtype=np.float32) / 6.0, mode="same")
        c1 = np.exp(-t * 165.0) * (hi * 0.75 + np.sin(2 * np.pi * 2850 * t) * 0.35 + np.sin(2 * np.pi * 5200 * t) * 0.20)
        t2 = np.maximum(0.0, t - 0.052)
        m2 = (t >= 0.052).astype(np.float32)
        c2 = m2 * np.exp(-t2 * 190.0) * (hi * 0.62 + np.sin(2 * np.pi * 2150 * t2) * 0.30)
        sig = (c1 + c2 * 0.85) * 0.52
        return np.stack([sig * 0.96, sig * 1.04], axis=1)

    if kind == "data_tick":
        sig = (np.sin(2 * np.pi * 1320 * t) * 0.6 + np.sin(2 * np.pi * 2640 * t) * 0.4) * np.exp(-t * 55.0) * 0.32
        return np.stack([sig, sig], axis=1)

    if kind == "highlighter":
        noise = rng.standard_normal(n).astype(np.float32)
        kernel = np.ones(10, dtype=np.float32) / 10.0
        band = np.convolve(noise, kernel, mode="same") - np.convolve(noise, np.ones(40, dtype=np.float32) / 40.0, mode="same")
        env = np.sin(np.pi * (t / max(0.01, duration_sec))) ** 1.4
        sig = band * env * 0.45
        return np.stack([sig, sig], axis=1)

    if kind == "paper_rustle":
        noise = rng.standard_normal(n).astype(np.float32)
        hi = noise - np.convolve(noise, np.ones(12, dtype=np.float32) / 12.0, mode="same")
        env = (np.sin(np.pi * (t / max(0.01, duration_sec))) ** 1.1) * (0.7 + 0.3 * np.sin(2 * np.pi * 18 * t))
        sig = hi * env * 0.42
        return np.stack([sig * 0.92, sig * 1.08], axis=1)

    if kind == "marker_scratch":
        noise = rng.standard_normal(n).astype(np.float32)
        k1 = np.ones(8, dtype=np.float32) / 8.0
        k2 = np.ones(28, dtype=np.float32) / 28.0
        band = np.convolve(noise, k1, mode="same") - np.convolve(noise, k2, mode="same")
        squeak = 0.16 * np.sin(2 * np.pi * (2400 + 380 * np.sin(2 * np.pi * 6 * t)) * t)
        env = np.sin(np.pi * (t / max(0.01, duration_sec))) ** 1.3
        sig = (band * 0.85 + squeak) * env * 0.40
        return np.stack([sig, sig], axis=1)

    if kind == "radar_ping":
        ping = (np.sin(2 * np.pi * 1480 * t) * 0.72 + np.sin(2 * np.pi * 2960 * t) * 0.22) * np.exp(-t * 6.5)
        sig = ping * 0.34
        return np.stack([sig * 0.95, sig * 1.05], axis=1)

    if kind in {"teletype_tick", "typewriter_ding"}:
        noise = rng.standard_normal(n).astype(np.float32)
        sig = (noise * 0.45 + np.sin(2 * np.pi * 1950 * t) * 0.55) * np.exp(-t * 95.0) * 0.34
        return np.stack([sig, sig], axis=1)

    if kind == "riser_boom":
        p = t / max(0.01, duration_sec)
        split = 0.72
        rise_m = (p < split).astype(np.float32)
        hit_m = (p >= split).astype(np.float32)
        rp = np.clip(p / split, 0.0, 1.0)
        r_freq = 70.0 + 340.0 * (rp ** 2.1)
        r_sig = np.sin(2 * np.pi * np.cumsum(r_freq) / SR) * (rp ** 2.4) * rise_m * 0.34
        ht = np.maximum(0.0, t - split * duration_sec)
        h_freq = 92.0 * np.exp(-ht * 5.8) + 34.0
        h_sig = np.sin(2 * np.pi * np.cumsum(h_freq) / SR) * np.exp(-ht * 4.2) * hit_m * 0.58
        sig = r_sig + h_sig
        return np.stack([sig, sig], axis=1)

    sig = np.sin(2 * np.pi * 880 * t) * np.exp(-t * 45.0) * 0.25
    return np.stack([sig, sig], axis=1)


def _get_sfx_audio(kind: str, duration_sec: float = 0.55, variant_idx: int = 0) -> np.ndarray:
    """Prefers real studio-recorded CC0 1.0 SFX from assets/audio/sfx/; falls back to synth if missing."""
    real = _load_cc0_sfx(kind, variant_idx=variant_idx)
    if real is not None and len(real) > 64:
        return real
    return synthesize_sfx(kind, duration_sec)


def generate_documentary_score(path, duration_sec, style="think_school", sfx_events=None, is_short=False, music_drops=None, mood=None):
    """
    V146 Real CC0 Cinema Score:
    - Uses real studio-recorded CC0 1.0 music beds from assets/audio/bgm/ with Multi-Act Crossfading
      (Hook -> Investigation -> Climax -> Payoff) + automatic procedural fallback if assets are absent.
    - Applies 4-Stage Dynamic Emotion Arc + 0.55s Strategic Silence Drops before shocking twists/stats.
    """
    n = max(SR, int(math.ceil(duration_sec * SR)))
    t = np.arange(n, dtype=np.float32) / SR

    cc0_bed = _build_cc0_bgm_bed(n, float(duration_sec), style=style, is_short=is_short, mood=mood)
    if cc0_bed is not None:
        left = cc0_bed[:, 0].copy()
        right = cc0_bed[:, 1].copy()
    else:
        # Procedural fallback (zero-crash guarantee)
        progressions = {
            "think_school": [(110.0, 130.81, 164.81, 220.0), (87.31, 130.81, 174.61, 220.0), (98.0, 146.83, 196.0, 246.94), (82.41, 123.47, 164.81, 196.0)],
            "nitish_rajput": [(98.0, 116.54, 146.83, 196.0), (77.78, 116.54, 155.56, 196.0), (87.31, 130.81, 174.61, 207.65), (73.42, 110.0, 146.83, 185.0)],
            "bbc_dispatch": [(130.81, 155.56, 196.0, 261.63), (116.54, 146.83, 174.61, 233.08), (103.83, 130.81, 155.56, 207.65), (98.0, 146.83, 196.0, 246.94)],
            "abhi_niyu": [(146.83, 174.61, 220.0, 293.66), (116.54, 146.83, 174.61, 233.08), (130.81, 164.81, 196.0, 261.63), (110.0, 130.81, 164.81, 220.0)],
        }
        chords = progressions.get(style, progressions["think_school"])
        bar_sec = 3.0 if is_short else 4.0
        left = np.zeros(n, dtype=np.float32)
        right = np.zeros(n, dtype=np.float32)
        num_bars = int(math.ceil(duration_sec / bar_sec))
        for b_idx in range(num_bars):
            s_i = int(b_idx * bar_sec * SR)
            e_i = min(n, int((b_idx + 1) * bar_sec * SR))
            if e_i <= s_i:
                continue
            tb = t[s_i:e_i]
            seg_len = e_i - s_i
            fade_n = min(seg_len // 4, int(0.35 * SR))
            env = np.ones(seg_len, dtype=np.float32)
            if fade_n > 0:
                env[:fade_n] = np.linspace(0.25, 1.0, fade_n, dtype=np.float32)
                env[-fade_n:] = np.linspace(1.0, 0.25, fade_n, dtype=np.float32)
            f0, f1, f2, f3 = chords[b_idx % len(chords)]
            bass = 0.34 * np.sin(2 * np.pi * (f0 * 0.5) * tb)
            pad_l = (0.20 * np.sin(2 * np.pi * f0 * tb) + 0.16 * np.sin(2 * np.pi * (f1 * 1.003) * tb) + 0.14 * np.sin(2 * np.pi * f2 * tb))
            pad_r = (0.20 * np.sin(2 * np.pi * (f0 * 0.997) * tb) + 0.16 * np.sin(2 * np.pi * f1 * tb) + 0.14 * np.sin(2 * np.pi * (f3 * 1.002) * tb))
            left[s_i:e_i] += (bass + pad_l) * env * 0.26
            right[s_i:e_i] += (bass + pad_r) * env * 0.26

    # Optional inline SFX mixing when caller passes sfx_events directly
    for idx, ev in enumerate(sfx_events or []):
        t_ev = float(ev.get("time", 0.0))
        kind = str(ev.get("kind", "whoosh"))
        gain = float(ev.get("gain", 0.72))
        dur = float(ev.get("duration", 1.05 if kind == "riser_boom" else (0.55 if kind in {"whoosh", "impact_boom", "riser", "paper_rustle", "marker_scratch", "radar_ping", "braam"} else 0.28)))
        sfx = _get_sfx_audio(kind, dur, variant_idx=idx) * gain
        pos = max(0, int(t_ev * SR))
        end = min(n, pos + len(sfx))
        if end > pos:
            left[pos:end] += sfx[: end - pos, 0]
            right[pos:end] += sfx[: end - pos, 1]

    # 4-Stage Dynamic Emotion Arc (Hook tension -> Investigation drive -> Climax swell -> Payoff resolve)
    prog_all = t / max(1.0, float(duration_sec))
    emo_env = np.where(
        prog_all < 0.14, 0.88 + 0.14 * (prog_all / 0.14),
        np.where(prog_all < 0.64, 0.96, np.where(prog_all < 0.87, 1.16, 0.86))
    ).astype(np.float32)
    left *= emo_env
    right *= emo_env

    # Strategic Silence Drops (0.55s near-silence right before shocking twists/stats so voice & riser hit hard!)
    for drop_t in (music_drops or []):
        d_s = max(0, int((float(drop_t) - 0.08) * SR))
        d_e = min(n, int((float(drop_t) + 0.52) * SR))
        if d_e > d_s + 200:
            d_len = d_e - d_s
            ramp = min(d_len // 4, int(0.08 * SR))
            duck = np.full(d_len, 0.04, dtype=np.float32)
            duck[:ramp] = np.linspace(1.0, 0.04, ramp, dtype=np.float32)
            duck[-ramp:] = np.linspace(0.04, 1.0, ramp, dtype=np.float32)
            left[d_s:d_e] *= duck
            right[d_s:d_e] *= duck

    # Smooth 1.2s fade-in and 1.8s fade-out on master bed
    fi = min(n // 5, int(1.2 * SR))
    fo = min(n // 5, int(1.8 * SR))
    if fi > 0:
        fade_in = np.linspace(0.0, 1.0, fi, dtype=np.float32)
        left[:fi] *= fade_in
        right[:fi] *= fade_in
    if fo > 0:
        fade_out = np.linspace(1.0, 0.0, fo, dtype=np.float32)
        left[-fo:] *= fade_out
        right[-fo:] *= fade_out

    stereo = np.stack([left, right], axis=1)
    return _write_stereo_wav(path, stereo)


def render_sfx_track(path, duration_sec, sfx_events):
    """V146: Real CC0 Studio SFX on their own stereo stem so they are never ducked with the music bed."""
    n = max(SR, int(math.ceil(max(1.0, float(duration_sec)) * SR)))
    left = np.zeros(n, dtype=np.float32)
    right = np.zeros(n, dtype=np.float32)
    for idx, ev in enumerate(sfx_events or []):
        t_ev = float(ev.get("time", 0.0))
        kind = str(ev.get("kind", "whoosh"))
        gain = float(ev.get("gain", 0.58))
        dur = float(ev.get("duration", 1.05 if kind == "riser_boom" else (0.55 if kind in {"whoosh", "impact_boom", "riser", "paper_rustle", "marker_scratch", "radar_ping", "braam"} else 0.28)))
        sfx = _get_sfx_audio(kind, dur, variant_idx=idx) * gain
        pos = max(0, int(t_ev * SR))
        end = min(n, pos + len(sfx))
        if end > pos:
            left[pos:end] += sfx[: end - pos, 0]
            right[pos:end] += sfx[: end - pos, 1]
    return _write_stereo_wav(path, np.stack([left, right], axis=1))


def build_synced_voice_track(beats, audio_by_id, out_wav, sample_rate=SR):
    """V111.1 Sample-exact voice concatenation: pads/trims each beat WAV to exact beat['duration']
    so long-form & Shorts voiceover never drifts from rendered video frames, captions, or SFX."""
    out_wav = Path(out_wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    chunks = []
    for b in beats:
        dur = max(0.05, float(b.get("duration") or 0.0))
        target_n = max(1, int(round(dur * sample_rate)))
        a_info = (audio_by_id or {}).get(b["id"]) or {}
        wav_path = a_info.get("path")
        arr = np.zeros(target_n, dtype=np.float32)
        if wav_path and Path(wav_path).exists():
            try:
                with wave.open(str(wav_path), "rb") as w:
                    ch = w.getnchannels()
                    sw = w.getsampwidth()
                    fr = w.getframerate()
                    raw = w.readframes(w.getnframes())
                if sw == 2 and raw:
                    pcm = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
                    if ch > 1:
                        pcm = pcm.reshape(-1, ch).mean(axis=1)
                    if fr != sample_rate and len(pcm) > 1:
                        new_len = max(1, int(round(len(pcm) * sample_rate / fr)))
                        pcm = np.interp(
                            np.linspace(0, len(pcm) - 1, new_len, dtype=np.float32),
                            np.arange(len(pcm), dtype=np.float32),
                            pcm,
                        ).astype(np.float32)
                    copy_n = min(len(pcm), target_n)
                    arr[:copy_n] = pcm[:copy_n]
                    if len(pcm) > target_n:
                        fade_n = min(int(0.012 * sample_rate), target_n)
                        if fade_n > 1:
                            arr[-fade_n:] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)
            except Exception:
                pass
        chunks.append(arr)
    full = np.concatenate(chunks) if chunks else np.zeros(sample_rate, dtype=np.float32)
    clipped = np.clip(full, -0.98, 0.98)
    pcm16 = (clipped * 32767.0).astype("<i2")
    with wave.open(str(out_wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(pcm16.tobytes())
    return out_wav


def master_video_with_sound_design(video_in, voice_in, score_wav, output_mp4, is_short=False, sfx_wav=None, sfx_volume=0.82, score_volume=None, cinema_master=False):
    """
    Broadcast-grade FFmpeg mastering:
    - Voiceover EQ (warm low-shelf + presence boost + highpass rumble cut)
    - Sidechain ducking (real CC0 score automatically ducks -10dB under narration and rises cleanly in pauses)
    - EBU R128 loudness normalization (-16 LUFS for Long Documentary, -14 LUFS for Shorts)
    """
    target_lufs = -14 if is_short else -16
    score_vol = float(score_volume) if score_volume is not None else (0.28 if is_short else 0.24)
    inputs = ["-i", str(video_in), "-i", str(voice_in), "-i", str(score_wav)]
    if sfx_wav:
        inputs += ["-i", str(sfx_wav)]
        mix = (f"[3:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,volume={float(sfx_volume)}[fx];"
               f"[voice][duck][fx]amix=inputs=3:duration=first:normalize=0,")
    else:
        mix = "[voice][duck]amix=inputs=2:duration=first:normalize=0,"
    run_ff(
        [
            *inputs,
            "-filter_complex",
            (
                f"[1:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
                f"highpass=f=75,equalizer=f=220:width_type=o:width=1.2:g=1.8,"
                f"equalizer=f=3200:width_type=o:width=1.5:g=2.2,asplit=2[voice][side];"
                f"[2:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,volume={score_vol}[bed];"
                f"[bed][side]sidechaincompress=threshold=0.018:ratio=7:attack=20:release=320[duck];"
                + mix +
                f"loudnorm=I={target_lufs}:TP=-1.5:LRA=8[aout]"
            ),
            "-map", "0:v:0", "-map", "[aout]",
            *(
                ["-vf", "eq=contrast=1.04:saturation=1.08:brightness=0.004,unsharp=5:5:0.28:3:3:0.0,noise=alls=3:allf=t+u",
                 "-c:v", "libx264", "-preset", "slow", "-crf", "15", "-profile:v", "high", "-level", "4.2", "-tune", "film", "-pix_fmt", "yuv420p"]
                if cinema_master else ["-c:v", "copy"]
            ),
            "-c:a", "aac", "-b:a", "320k", "-ar", "48000",
            "-shortest", "-movflags", "+faststart", str(output_mp4),
        ],
        timeout=3600,
    )
    return output_mp4
