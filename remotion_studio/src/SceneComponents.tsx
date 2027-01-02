import React from "react";
import {
  AbsoluteFill,
  Img,
  OffthreadVideo,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { CaptionChunk, MediaAsset, RemotionBeat, StoryMood } from "./types";

const resolveSrc = (src: string) => {
  if (!src) return "";
  if (src.startsWith("http://") || src.startsWith("https://")) return src;
  return staticFile(src);
};

export const moodAccent = (mood?: StoryMood): string => {
  if (mood === "tech") return "#38BDF8";
  if (mood === "economy" || mood === "history") return "#F5C438";
  return "#DC2626";
};

// ---------------------------------------------------------------------------
// 1. Clean White + Glowing Orange Active-Word Subtitles (Exact PhUy2dFrwY4 Style)
// ---------------------------------------------------------------------------
export const OrangeSubtitles: React.FC<{
  captions: CaptionChunk[];
  isShort?: boolean;
}> = ({ captions, isShort = false }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;

  const cue = (captions || []).find(
    (c) => t >= c.start - 0.04 && t <= (c.show_until ?? c.end) + 0.06
  );
  if (!cue || !cue.words?.length) return null;

  let activeIdx = -1;
  cue.words.forEach((w, i) => {
    if (w.start <= t) activeIdx = i;
  });

  const enter = Math.min(1, Math.max(0, (t - cue.start) / 0.14));
  const dy = (1 - enter) * 14;

  return (
    <div
      style={{
        position: "absolute",
        left: isShort ? 56 : 160,
        right: isShort ? 56 : 160,
        bottom: isShort ? "19%" : "7.5%",
        display: "flex",
        justifyContent: "center",
        pointerEvents: "none",
        transform: `translateY(${dy}px)`,
        opacity: Math.max(0.25, enter),
      }}
    >
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          alignItems: "baseline",
          columnGap: isShort ? 16 : 14,
          rowGap: 6,
          textAlign: "center",
          fontFamily: "Inter, system-ui, -apple-system, sans-serif",
          fontWeight: 800,
          fontSize: isShort ? 48 : 44,
          lineHeight: 1.28,
          letterSpacing: "0.0em",
          textShadow: "0 4px 14px rgba(0,0,0,0.95), 0 0 6px rgba(0,0,0,0.95)",
        }}
      >
        {cue.words.map((w, i) => {
          const isAct = i === activeIdx;
          return (
            <span
              key={`${i}-${w.text}`}
              style={{
                color: isAct ? "#FF8E24" : "#FFFFFF",
                padding: "0 2px",
                display: "inline-block",
                transform: isAct ? "scale(1.06)" : "scale(1.0)",
              }}
            >
              {w.text}
            </span>
          );
        })}
      </div>
    </div>
  );
};

// ---------------------------------------------------------------------------
// 2. Minimalist Gold/White Editorial Top Header (Zero Boxy News Clutter)
// ---------------------------------------------------------------------------
export const EditorialTopHeader: React.FC<{
  kicker: string;
  headline: string;
  isShort?: boolean;
  mood?: StoryMood;
}> = ({ kicker, headline, isShort = false, mood }) => {
  const cleanKicker = (kicker || "").trim().toLowerCase() === (headline || "").trim().toLowerCase() ? "WORLD TALK BRIEF" : kicker;
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 16, stiffness: 120 } });
  const kickerCol = mood === "tech" ? "#38BDF8" : "#F5C438";

  return (
    <div
      style={{
        position: "absolute",
        top: 0,
        left: 0,
        right: 0,
        padding: isShort ? "40px 44px 32px" : "42px 72px 40px",
        background:
          "linear-gradient(180deg, rgba(4,8,16,0.90) 0%, rgba(4,8,16,0.48) 70%, rgba(4,8,16,0) 100%)",
        textAlign: isShort ? "center" : "left",
        transform: `translateY(${(1 - pop) * -22}px)`,
        opacity: pop,
      }}
    >
      <div
        style={{
          color: kickerCol,
          fontFamily: "Inter, system-ui, sans-serif",
          fontWeight: 800,
          fontSize: isShort ? 22 : 21,
          letterSpacing: "0.14em",
          textTransform: "uppercase",
          marginBottom: 6,
        }}
      >
        {cleanKicker || "WORLD TALK BRIEF"}
      </div>
      <div
        style={{
          color: "#FFFFFF",
          fontFamily: "Inter, system-ui, sans-serif",
          fontWeight: 900,
          fontSize: isShort ? 42 : 44,
          lineHeight: 1.12,
          textShadow: "0 4px 18px rgba(0,0,0,0.88)",
        }}
      >
        {headline}
      </div>
    </div>
  );
};

// ---------------------------------------------------------------------------
// 3. 3D Tilted Archival Polaroid Card (Exact PhUy2dFrwY4 Floating Polaroid!)
// ---------------------------------------------------------------------------
export const PolaroidCard3D: React.FC<{
  asset: MediaAsset;
  caption: string;
  isShort?: boolean;
  tiltDeg?: number;
  delayFrames?: number;
  offsetX?: number;
  offsetY?: number;
  scaleFactor?: number;
}> = ({
  asset,
  caption,
  isShort = false,
  tiltDeg = -2.4,
  delayFrames = 0,
  offsetX = 0,
  offsetY = 0,
  scaleFactor = 1.0,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const f = Math.max(0, frame - delayFrames);
  const pop = spring({ frame: f, fps, config: { damping: 13, stiffness: 115 } });
  const rotY = interpolate(pop, [0, 1], [18, 0]);
  const floatY = Math.sin(f / 18) * 5;

  const cardW = Math.round((isShort ? 660 : 540) * scaleFactor);
  const imgH = Math.round((isShort ? 430 : 340) * scaleFactor);

  return (
    <div
      style={{
        position: "absolute",
        ...(isShort
          ? { top: 130 + offsetY, left: "50%", marginLeft: -cardW / 2 + offsetX }
          : { top: 145 + offsetY, right: 78 - offsetX }),
        width: cardW,
        perspective: 1400,
        opacity: Math.min(1, f / 6),
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          backgroundColor: "#ECE7DA",
          padding: "16px 16px 18px 16px",
          borderRadius: 6,
          boxShadow: "0 28px 65px rgba(0,0,0,0.72), 0 0 0 2px rgba(200,192,175,0.6)",
          transform: `translateY(${(1 - pop) * 48 + floatY}px) scale(${0.86 + 0.14 * pop}) rotateY(${rotY}deg) rotateZ(${tiltDeg}deg)`,
          transformStyle: "preserve-3d",
        }}
      >
        <div
          style={{
            width: "100%",
            height: imgH,
            overflow: "hidden",
            backgroundColor: "#0f172a",
            border: "2px solid rgba(30,34,42,0.45)",
          }}
        >
          {asset.kind === "footage" ? (
            <OffthreadVideo
              src={resolveSrc(asset.src)}
              muted
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                objectPosition: asset.facePos || "50% 25%",
              }}
            />
          ) : (
            <Img
              src={resolveSrc(asset.src)}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                objectPosition: asset.facePos || "50% 25%",
                filter: "contrast(1.1) saturate(1.08)",
              }}
            />
          )}
        </div>
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            marginTop: 12,
            paddingLeft: 4,
            paddingRight: 4,
          }}
        >
          <div>
            <div
              style={{
                color: "#14171f",
                fontFamily: "Inter, system-ui, sans-serif",
                fontWeight: 900,
                fontSize: Math.round((isShort ? 26 : 22) * scaleFactor),
                letterSpacing: "-0.01em",
                textTransform: "uppercase",
              }}
            >
              {(caption || "WORLD TALK BRIEF").slice(0, 28)}
            </div>
            <div
              style={{
                color: "#5e5a50",
                fontFamily: "Inter, system-ui, sans-serif",
                fontWeight: 600,
                fontSize: Math.round((isShort ? 15 : 13) * scaleFactor),
                marginTop: 2,
              }}
            >
              WORLD TALK BRIEF ARCHIVE
            </div>
          </div>
          <div
            style={{
              width: 34,
              height: 34,
              borderRadius: "50%",
              backgroundColor: "#141822",
              color: "#f5f2ea",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              fontFamily: "Inter, system-ui, sans-serif",
              fontWeight: 900,
              fontSize: 11,
            }}
          >
            WTB
          </div>
        </div>
      </div>
    </div>
  );
};

// ---------------------------------------------------------------------------
// 3b. Cascading Multi-Polaroid Collage (Exact PhUy2dFrwY4 00:18 & 00:50!)
// ---------------------------------------------------------------------------
export const PolaroidCollage3D: React.FC<{
  assets: MediaAsset[];
  fallbackCaption: string;
  isShort?: boolean;
}> = ({ assets, fallbackCaption, isShort = false }) => {
  const picks = (assets || []).slice(0, 3);
  const layouts = isShort
    ? [
        { ox: -105, oy: 70, tilt: -3.8, delay: 4, sc: 0.88 },
        { ox: 105, oy: 385, tilt: 3.2, delay: 26, sc: 0.88 },
        { ox: -75, oy: 705, tilt: -2.4, delay: 50, sc: 0.88 },
      ]
    : [
        { ox: -160, oy: -10, tilt: -3.8, delay: 4, sc: 0.80 },
        { ox: 20, oy: 105, tilt: 2.8, delay: 28, sc: 0.80 },
        { ox: -80, oy: 190, tilt: -1.8, delay: 52, sc: 0.78 },
      ];
  return (
    <>
      {picks.map((a, idx) => {
        const ly = layouts[idx];
        return (
          <PolaroidCard3D
            key={idx}
            asset={a}
            caption={a.label || fallbackCaption}
            isShort={isShort}
            tiltDeg={ly.tilt}
            delayFrames={ly.delay}
            offsetX={ly.ox}
            offsetY={ly.oy}
            scaleFactor={ly.sc}
          />
        );
      })}
    </>
  );
};

// ---------------------------------------------------------------------------
// 4. Full-Screen Documentary B-Roll & Rapid Multi-Photo Montage (Face-Safe!)
// ---------------------------------------------------------------------------
export const BrollCinemaScene: React.FC<{
  beat: RemotionBeat;
  isShort?: boolean;
  mood?: StoryMood;
}> = ({ beat, isShort = false, mood }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const assets = beat.assets || [];
  if (!assets.length) return null;

  const shotCount = Math.min(6, assets.length);
  const shotFrames = Math.max(1, Math.floor(durationInFrames / shotCount));
  const activeShot = Math.min(shotCount - 1, Math.floor(frame / shotFrames));
  const localF = frame - activeShot * shotFrames;
  const asset = assets[activeShot];

  // V147 4-Way Dynamic Ken Burns Motion (Zoom-In, Zoom-Out, Pan-Right, Pan-Left)
  const mode = activeShot % 4;
  let zoom = 1.08;
  let tx = 0;
  if (mode === 0) {
    zoom = interpolate(localF, [0, shotFrames], [1.03, 1.13], { extrapolateRight: "clamp" });
  } else if (mode === 1) {
    zoom = interpolate(localF, [0, shotFrames], [1.13, 1.03], { extrapolateRight: "clamp" });
  } else if (mode === 2) {
    zoom = 1.12;
    tx = interpolate(localF, [0, shotFrames], [-18, 18], { extrapolateRight: "clamp" });
  } else {
    zoom = 1.12;
    tx = interpolate(localF, [0, shotFrames], [18, -18], { extrapolateRight: "clamp" });
  }

  // V158: Smooth 6-frame cinematic whip-zoom punch on every shot cut + crisp 2-frame DSLR flash
  const cutPunch = activeShot > 0 && localF < 6 ? interpolate(localF, [0, 6], [1.07, 1.0], { extrapolateRight: "clamp" }) : 1.0;
  const effZoom = zoom * cutPunch;
  const flashOpacity = activeShot > 0 && localF < 4 ? interpolate(localF, [0, 3], [0.22, 0], { extrapolateRight: "clamp" }) : 0;
  const glowColor = mood === "tech" ? "rgba(56,189,248,0.16)" : mood === "economy" || mood === "history" ? "rgba(245,196,56,0.14)" : "rgba(220,38,38,0.14)";

  return (
    <AbsoluteFill style={{ backgroundColor: "#060b14", overflow: "hidden" }}>
      {asset.kind === "footage" ? (
        <OffthreadVideo
          src={resolveSrc(asset.src)}
          muted
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            objectPosition: asset.facePos || "50% 18%",
            transform: `translateX(${tx}px) scale(${effZoom})`,
            filter: "contrast(1.12) saturate(1.12)",
          }}
        />
      ) : (
        <Img
          src={resolveSrc(asset.src)}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            objectPosition: asset.facePos || "50% 18%",
            transform: `translateX(${tx}px) scale(${effZoom})`,
            filter: "contrast(1.12) saturate(1.14)",
          }}
        />
      )}
      <AbsoluteFill
        style={{
          background:
            `radial-gradient(circle at 50% 45%, rgba(0,0,0,0) 42%, rgba(4,8,16,0.78) 100%), linear-gradient(0deg, rgba(4,8,16,0.82) 0%, ${glowColor} 22%, rgba(0,0,0,0) 40%)`,
        }}
      />
      {beat.markerFocus && activeShot === 0 && (() => {
        const fp = String(asset.facePos || "50% 34%").split(/\s+/);
        const cxP = parseFloat(fp[0]) || 50;
        const cyP = parseFloat(fp[1]) || 34;
        return (
          <HandDrawnMarkerCircle
            cxPct={cxP}
            cyPct={cyP}
            rx={isShort ? 175 : 165}
            ry={isShort ? 145 : 125}
            color="#EF4444"
            delayFrames={14}
          />
        );
      })()}
      {flashOpacity > 0 && (
        <AbsoluteFill style={{ backgroundColor: `rgba(255,255,255,${flashOpacity})`, pointerEvents: "none" }} />
      )}
      {shotCount > 1 && (
        <div
          style={{
            position: "absolute",
            top: isShort ? 136 : 44,
            right: isShort ? 36 : 196,
            display: "flex",
            gap: 6,
            pointerEvents: "none",
          }}
        >
          {Array.from({ length: shotCount }).map((_, si) => (
            <div
              key={si}
              style={{
                width: si === activeShot ? 26 : 8,
                height: 5,
                borderRadius: 4,
                backgroundColor: si === activeShot ? "#F5C438" : "rgba(255,255,255,0.32)",
                boxShadow: si === activeShot ? "0 0 10px rgba(245,196,56,0.7)" : "none",
              }}
            />
          ))}
        </div>
      )}
      <EditorialTopHeader kicker={beat.chapter} headline={beat.headline} isShort={isShort} mood={mood} />
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// 5. Nitish Rajput A-to-Z 3D Step Chain (Dynamic Multi-Photo Sequence!)
// ---------------------------------------------------------------------------
export const StepChain3D: React.FC<{
  beat: RemotionBeat;
  isShort?: boolean;
  mood?: StoryMood;
}> = ({ beat, isShort = false, mood }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const steps = (beat.steps && beat.steps.length >= 2
    ? beat.steps
    : beat.narration
        .split(/(?<=[.!?])\s+/)
        .filter((s) => s.trim().length > 10)
        .slice(0, 3)
  ).slice(0, 3);

  const assets = beat.assets || [];

  return (
    <AbsoluteFill
      style={{
        background: "radial-gradient(circle at 50% 25%, #12213d 0%, #060b16 75%)",
        padding: isShort ? "240px 48px 260px" : "170px 80px 150px",
        display: "flex",
        flexDirection: isShort ? "column" : "row",
        alignItems: "center",
        justifyContent: "center",
        gap: isShort ? 34 : 38,
      }}
    >
      <EditorialTopHeader kicker={beat.chapter || "HOW IT UNFOLDED"} headline={beat.headline} isShort={isShort} mood={mood} />
      {steps.map((stepTxt, idx) => {
        const delay = idx * 16;
        const pop = spring({ frame: Math.max(0, frame - delay), fps, config: { damping: 14, stiffness: 120 } });
        const imgAsset = assets[idx % Math.max(1, assets.length)];
        return (
          <div
            key={idx}
            style={{
              flex: 1,
              width: isShort ? "100%" : undefined,
              backgroundColor: "rgba(15, 23, 42, 0.92)",
              border: "2px solid rgba(245, 196, 56, 0.55)",
              borderRadius: 18,
              overflow: "hidden",
              boxShadow: "0 24px 55px rgba(0,0,0,0.65)",
              transform: `perspective(1200px) translateY(${(1 - pop) * 40}px) rotateX(${(1 - pop) * 14}deg) scale(${0.92 + 0.08 * pop})`,
              opacity: pop,
            }}
          >
            {imgAsset && imgAsset.kind === "photo" && (
              <div style={{ width: "100%", height: isShort ? 210 : 250, overflow: "hidden" }}>
                <Img
                  src={resolveSrc(imgAsset.src)}
                  style={{
                    width: "100%",
                    height: "100%",
                    objectFit: "cover",
                    objectPosition: imgAsset.facePos || "50% 25%",
                  }}
                />
              </div>
            )}
            <div style={{ padding: "20px 24px" }}>
              <div
                style={{
                  color: "#F5C438",
                  fontFamily: "Inter, system-ui, sans-serif",
                  fontWeight: 900,
                  fontSize: 20,
                  letterSpacing: "0.1em",
                  marginBottom: 8,
                }}
              >
                STEP 0{idx + 1}
              </div>
              <div
                style={{
                  color: "#F8FAFC",
                  fontFamily: "Inter, system-ui, sans-serif",
                  fontWeight: 700,
                  fontSize: isShort ? 26 : 24,
                  lineHeight: 1.32,
                }}
              >
                {stepTxt.slice(0, 95)}
              </div>
            </div>
          </div>
        );
      })}
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// 6. 3D Evidence Document + Live Sweeping Yellow Highlighter (Nitish Rajput Style!)
// ---------------------------------------------------------------------------
export const DocumentHighlight3D: React.FC<{
  beat: RemotionBeat;
  isShort?: boolean;
  mood?: StoryMood;
}> = ({ beat, isShort = false, mood }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 110 } });
  const hiWidth = interpolate(frame, [10, Math.min(48, durationInFrames - 5)], [0, 100], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const quote = (beat.quote || beat.narration || "").slice(0, 185);
  const bgAsset = beat.assets?.[0];

  return (
    <AbsoluteFill style={{ backgroundColor: "#070c17" }}>
      {bgAsset && bgAsset.kind === "photo" && (
        <Img
          src={resolveSrc(bgAsset.src)}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            filter: "blur(10px) brightness(0.32)",
            transform: "scale(1.08)",
          }}
        />
      )}
      <EditorialTopHeader kicker="VERIFIED RECORD" headline={beat.headline} isShort={isShort} mood={mood} />
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", padding: isShort ? 52 : 120 }}>
        <div
          style={{
            width: isShort ? "96%" : "72%",
            backgroundColor: "#F3EFE4",
            color: "#111827",
            borderRadius: 10,
            padding: isShort ? "48px 42px" : "56px 64px",
            boxShadow: "0 35px 80px rgba(0,0,0,0.75)",
            transform: `perspective(1400px) rotateX(${(1 - pop) * 18}deg) rotateZ(-1.4deg) translateY(${(1 - pop) * 50}px)`,
            opacity: pop,
          }}
        >
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              borderBottom: "3px solid #1f2937",
              paddingBottom: 14,
              marginBottom: 28,
              fontFamily: "Inter, system-ui, sans-serif",
              fontWeight: 900,
              fontSize: 20,
              letterSpacing: "0.1em",
              color: "#b91c1c",
            }}
          >
            <span>WORLD TALK BRIEF • INTELLIGENCE FILE</span>
            <span>EVIDENCE</span>
          </div>
          <div
            style={{
              position: "relative",
              fontFamily: "Georgia, serif",
              fontWeight: 700,
              fontSize: isShort ? 38 : 36,
              lineHeight: 1.45,
              color: "#111827",
            }}
          >
            {(() => {
              const hp = (beat.highlightPhrase || "").trim();
              const idxH = hp ? quote.toLowerCase().indexOf(hp.toLowerCase()) : -1;
              if (hp && idxH >= 0) {
                const pre = quote.slice(0, idxH);
                const mid = quote.slice(idxH, idxH + hp.length);
                const post = quote.slice(idxH + hp.length);
                return (
                  <>
                    “{pre}
                    <span
                      style={{
                        background: `linear-gradient(90deg, rgba(250, 204, 21, 0.82) ${hiWidth}%, rgba(250, 204, 21, 0) ${hiWidth}%)`,
                        padding: "2px 6px",
                        borderRadius: 4,
                        fontWeight: 900,
                      }}
                    >
                      {mid}
                    </span>
                    {post}”
                  </>
                );
              }
              return (
                <span
                  style={{
                    background: `linear-gradient(90deg, rgba(250, 204, 21, 0.76) ${hiWidth}%, rgba(250, 204, 21, 0) ${hiWidth}%)`,
                    padding: "2px 6px",
                    borderRadius: 4,
                  }}
                >
                  “{quote}”
                </span>
              );
            })()}
          </div>
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------------------
// 7. Animated Horizontal Timeline Track Overlay (Exact PhUy2dFrwY4 00:32 Style!)
// ---------------------------------------------------------------------------
export const TimelineTrackOverlay: React.FC<{
  headline: string;
  years: string[];
  isShort?: boolean;
}> = ({ headline, years, isShort = false }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const items = (years && years.length >= 3 ? years : ["2022", "2023", "2024", "2025", "2026"]).slice(0, 5);
  const progress = interpolate(frame, [6, Math.max(24, durationInFrames * 0.75)], [0, 100], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        position: "absolute",
        top: isShort ? "11%" : "8%",
        left: isShort ? 64 : 180,
        right: isShort ? 64 : 180,
        textAlign: "center",
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          color: "#FFFFFF",
          fontFamily: "Inter, system-ui, sans-serif",
          fontWeight: 900,
          fontSize: isShort ? 56 : 48,
          marginBottom: 34,
          textShadow: "0 4px 18px rgba(0,0,0,0.92)",
        }}
      >
        {headline}
      </div>
      <div style={{ position: "relative", height: 76, display: "flex", alignItems: "center", justifyContent: "space-between" }}>
        <div style={{ position: "absolute", left: 12, right: 12, top: 14, height: 5, backgroundColor: "rgba(255,255,255,0.28)", borderRadius: 4 }} />
        <div style={{ position: "absolute", left: 12, width: `${progress}%`, maxWidth: "calc(100% - 24px)", top: 14, height: 5, backgroundColor: "#F5C438", borderRadius: 4, boxShadow: "0 0 14px rgba(245,196,56,0.85)" }} />
        {items.map((yr, i) => {
          const threshold = (i / Math.max(1, items.length - 1)) * 100;
          const active = progress >= threshold - 2;
          const isLast = i === items.length - 1;
          return (
            <div key={yr} style={{ position: "relative", zIndex: 2, display: "flex", flexDirection: "column", alignItems: "center" }}>
              <div
                style={{
                  width: isLast && active ? 26 : 18,
                  height: isLast && active ? 26 : 18,
                  borderRadius: "50%",
                  backgroundColor: active ? "#F5C438" : "#E2E8F0",
                  boxShadow: active ? "0 0 18px rgba(245,196,56,0.95)" : "none",
                  marginBottom: 14,
                }}
              />
              <div
                style={{
                  color: isLast && active ? "#F5C438" : "#FFFFFF",
                  fontFamily: "Inter, system-ui, sans-serif",
                  fontWeight: isLast ? 900 : 700,
                  fontSize: isShort ? (isLast ? 34 : 28) : (isLast ? 32 : 25),
                  textShadow: "0 3px 12px rgba(0,0,0,0.95)",
                }}
              >
                {yr}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

// ---------------------------------------------------------------------------
// 8. Color-Coded Vertical Actor Stack (Exact PhUy2dFrwY4 00:22-00:24 Style!)
// ---------------------------------------------------------------------------
export const ActorStackOverlay: React.FC<{
  kicker: string;
  actors: string[];
  isShort?: boolean;
}> = ({ kicker, actors, isShort = false }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const list = (actors && actors.length >= 2 ? actors : ["UNITED STATES", "ALLIES", "OPPOSITION"]).slice(0, 4);

  return (
    <div
      style={{
        position: "absolute",
        top: isShort ? "8%" : "10%",
        left: isShort ? 64 : 84,
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          color: "#F5C438",
          fontFamily: "Inter, system-ui, sans-serif",
          fontWeight: 800,
          fontSize: isShort ? 26 : 22,
          letterSpacing: "0.14em",
          textTransform: "uppercase",
          marginBottom: 18,
          textShadow: "0 3px 12px rgba(0,0,0,0.9)",
        }}
      >
        {kicker || "KEY POWERS"}
      </div>
      {list.map((name, i) => {
        const pop = spring({ frame: Math.max(0, frame - i * 12), fps, config: { damping: 14, stiffness: 130 } });
        const barCol = i === list.length - 1 ? "#EF4444" : "#3B82F6";
        return (
          <div
            key={name}
            style={{
              display: "flex",
              alignItems: "center",
              gap: 18,
              marginBottom: 14,
              transform: `translateX(${(1 - pop) * -45}px)`,
              opacity: pop,
            }}
          >
            <div style={{ width: 9, height: isShort ? 58 : 50, borderRadius: 4, backgroundColor: barCol, boxShadow: `0 0 16px ${barCol}` }} />
            <div
              style={{
                color: "#FFFFFF",
                fontFamily: "Inter, system-ui, sans-serif",
                fontWeight: 900,
                fontSize: isShort ? 58 : 52,
                lineHeight: 1.05,
                textShadow: "0 5px 18px rgba(0,0,0,0.95)",
              }}
            >
              {name}
            </div>
          </div>
        );
      })}
    </div>
  );
};

// ---------------------------------------------------------------------------
// 9. Animated Count-Up Giant Gold Stat Overlay (Exact PhUy2dFrwY4 00:36 Style!)
// ---------------------------------------------------------------------------
export const StatImpactOverlay: React.FC<{
  display: string;
  label: string;
  kicker?: string;
  isShort?: boolean;
}> = ({ display, label, kicker = "KEY FIGURE", isShort = false }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const f = Math.max(0, frame - 8);
  const pop = spring({ frame: f, fps, config: { damping: 12, stiffness: 130 } });
  const countProg = 1 - Math.pow(1 - Math.min(1, f / 26), 3);

  // Animate numeric prefix smoothly from 0 -> target value
  const m = String(display || "").match(/^([^0-9]*)([0-9]+(?:[.,][0-9]+)?)(.*)$/);
  let animatedDisplay = display;
  if (m) {
    const [, pre, numStr, suf] = m;
    const rawNum = parseFloat(numStr.replace(/,/g, ""));
    if (!Number.isNaN(rawNum)) {
      const cur = rawNum * countProg;
      const formatted = numStr.includes(".") ? cur.toFixed(1) : Math.round(cur).toLocaleString("en-US");
      animatedDisplay = `${pre}${formatted}${suf}`;
    }
  }

  return (
    <div
      style={{
        position: "absolute",
        top: isShort ? "20%" : "14%",
        left: 48,
        right: 48,
        display: "flex",
        justifyContent: "center",
        transform: `scale(${0.82 + 0.18 * pop})`,
        opacity: pop,
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          backgroundColor: "rgba(6, 11, 22, 0.78)",
          border: "1.5px solid rgba(245, 196, 56, 0.48)",
          borderRadius: 20,
          padding: isShort ? "18px 36px" : "16px 38px",
          boxShadow: "0 18px 48px rgba(0,0,0,0.68)",
          textAlign: "center",
        }}
      >
      <div
        style={{
          color: "#F5C438",
          fontFamily: "Inter, system-ui, sans-serif",
          fontWeight: 800,
          fontSize: isShort ? 24 : 21,
          letterSpacing: "0.14em",
          textTransform: "uppercase",
          marginBottom: 6,
          textShadow: "0 3px 12px rgba(0,0,0,0.9)",
        }}
      >
        {kicker}
      </div>
      <div
        style={{
          color: "#F5C438",
          fontFamily: "Inter, system-ui, sans-serif",
          fontWeight: 900,
          fontSize: isShort ? 132 : 118,
          lineHeight: 1.0,
          textShadow: "0 8px 28px rgba(0,0,0,0.92)",
        }}
      >
        {animatedDisplay}
      </div>
      {label && (
        <div
          style={{
            color: "#FFFFFF",
            fontFamily: "Inter, system-ui, sans-serif",
            fontWeight: 700,
            fontSize: isShort ? 36 : 30,
            marginTop: 10,
            textShadow: "0 4px 16px rgba(0,0,0,0.92)",
          }}
        >
          {label}
        </div>
      )}
      </div>
    </div>
  );
};

// ---------------------------------------------------------------------------
// 10. V147 Nitish Rajput / Vox Animated Chapter Ribbon (Long-Form Chapter Transitions)
// ---------------------------------------------------------------------------
export const ChapterBannerRibbon: React.FC<{
  chapterNum: number;
  title: string;
  mood?: StoryMood;
}> = ({ chapterNum, title, mood }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (frame > 78) return null;
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 140 } });
  const exit = interpolate(frame, [62, 78], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const accent = moodAccent(mood);

  return (
    <div
      style={{
        position: "absolute",
        bottom: "16%",
        left: 72,
        display: "flex",
        alignItems: "center",
        gap: 14,
        backgroundColor: "rgba(6, 12, 24, 0.88)",
        borderLeft: `6px solid ${accent}`,
        padding: "12px 24px",
        borderRadius: "0 10px 10px 0",
        boxShadow: "0 14px 36px rgba(0,0,0,0.68)",
        transform: `translateX(${(1 - enter) * -60}px)`,
        opacity: enter * exit,
        pointerEvents: "none",
      }}
    >
      <span
        style={{
          color: accent,
          fontFamily: "Inter, system-ui, sans-serif",
          fontWeight: 900,
          fontSize: 20,
          letterSpacing: "0.14em",
        }}
      >
        {String(chapterNum).padStart(2, "0")}
      </span>
      <span
        style={{
          color: "#FFFFFF",
          fontFamily: "Inter, system-ui, sans-serif",
          fontWeight: 800,
          fontSize: 22,
          letterSpacing: "0.08em",
          textTransform: "uppercase",
        }}
      >
        {title.slice(0, 34)}
      </span>
    </div>
  );
};

// ---------------------------------------------------------------------------
// 11. V147 Persistent Subtle WTB Broadcast Bug (100% World Talk Brief Branding)
// ---------------------------------------------------------------------------
export const CinemaFrameOverlay: React.FC<{ isShort?: boolean }> = ({ isShort = false }) => {
  return (
    <div
      style={{
        position: "absolute",
        top: isShort ? 30 : 28,
        right: isShort ? 32 : 42,
        display: "flex",
        alignItems: "center",
        gap: 8,
        opacity: 0.48,
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          width: 8,
          height: 8,
          borderRadius: "50%",
          backgroundColor: "#DC2626",
        }}
      />
      <div
        style={{
          color: "#F8FAFC",
          fontFamily: "Inter, system-ui, sans-serif",
          fontWeight: 900,
          fontSize: isShort ? 20 : 18,
          letterSpacing: "0.16em",
          textShadow: "0 2px 8px rgba(0,0,0,0.85)",
        }}
      >
        WTB
      </div>
    </div>
  );
};


// ---------------------------------------------------------------------------
// V149 Cinematic Documentary Photo Backdrop (replaces repetitive Globe3D behind collages/timelines/actors)
// ---------------------------------------------------------------------------
export const CinemaPhotoBackdrop: React.FC<{
  asset?: MediaAsset;
  mood?: StoryMood;
}> = ({ asset, mood }) => {
  const accent = moodAccent(mood);
  return (
    <AbsoluteFill style={{ backgroundColor: "#060b16" }}>
      {asset && asset.kind === "photo" ? (
        <Img
          src={resolveSrc(asset.src)}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            objectPosition: asset.facePos || "50% 28%",
            filter: "blur(14px) brightness(0.30) saturate(1.15)",
            transform: "scale(1.10)",
          }}
        />
      ) : null}
      <AbsoluteFill
        style={{
          background: `radial-gradient(circle at 72% 38%, ${accent}22 0%, rgba(5,10,20,0.84) 68%, rgba(4,8,16,0.96) 100%)`,
        }}
      />
      <AbsoluteFill
        style={{
          backgroundImage:
            "linear-gradient(rgba(255,255,255,0.035) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.035) 1px, transparent 1px)",
          backgroundSize: "64px 64px",
        }}
      />
    </AbsoluteFill>
  );
};


// ---------------------------------------------------------------------------
// V153 Hand-Drawn Red/Gold Marker Circle (Nitish Rajput / Vox / Johnny Harris Evidence Focus!)
// ---------------------------------------------------------------------------
export const HandDrawnMarkerCircle: React.FC<{
  cxPct?: number;
  cyPct?: number;
  rx?: number;
  ry?: number;
  color?: string;
  delayFrames?: number;
}> = ({ cxPct = 50, cyPct = 42, rx = 145, ry = 105, color = "#EF4444", delayFrames = 12 }) => {
  const frame = useCurrentFrame();
  const prog = interpolate(frame, [delayFrames, delayFrames + 18], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  if (prog <= 0.01) return null;
  const eased = 1 - Math.pow(1 - prog, 3);
  const pathLen = 960;
  const dashOff = pathLen * (1 - eased);
  const w = rx * 2 + 44;
  const h = ry * 2 + 44;
  const cx = w / 2;
  const cy = h / 2;
  // Slightly organic hand-drawn double-loop ellipse path
  const d = `M ${cx - rx * 0.92} ${cy - ry * 0.22} C ${cx - rx * 1.04} ${cy - ry * 1.05}, ${cx + rx * 0.98} ${cy - ry * 1.08}, ${cx + rx * 0.96} ${cy - ry * 0.04} C ${cx + rx * 0.98} ${cy + ry * 0.98}, ${cx - rx * 0.96} ${cy + ry * 1.04}, ${cx - rx * 0.98} ${cy + ry * 0.06} C ${cx - rx * 0.98} ${cy - ry * 0.52}, ${cx - rx * 0.55} ${cy - ry * 0.88}, ${cx - rx * 0.15} ${cy - ry * 0.95}`;
  return (
    <div
      style={{
        position: "absolute",
        left: `${cxPct}%`,
        top: `${cyPct}%`,
        width: w,
        height: h,
        transform: "translate(-50%, -50%) rotate(-3deg)",
        pointerEvents: "none",
        filter: `drop-shadow(0 0 12px ${color}88)`,
      }}
    >
      <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} fill="none">
        <path
          d={d}
          stroke={color}
          strokeWidth={7}
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeDasharray={pathLen}
          strokeDashoffset={dashOff}
          opacity={0.94}
        />
      </svg>
    </div>
  );
};

// ---------------------------------------------------------------------------
// V153 Animated Broadcast Comparison Chart (Exact Script-Spoken Numbers!)
// ---------------------------------------------------------------------------
export const StatChart3D: React.FC<{
  beat: RemotionBeat;
  isShort?: boolean;
  mood?: StoryMood;
}> = ({ beat, isShort = false, mood }) => {
  const frame = useCurrentFrame();
  const accent = moodAccent(mood);
  const bars = (beat.compareBars && beat.compareBars.length >= 2)
    ? beat.compareBars.slice(0, 3)
    : [
        { label: "PRIMARY", value: 78, display: "78%", accent: true },
        { label: "BASELINE", value: 22, display: "22%", accent: false },
      ];
  const maxVal = Math.max(1, ...bars.map((b) => Math.abs(b.value) || 1));
  const bgAsset = beat.assets?.[0];

  return (
    <AbsoluteFill style={{ backgroundColor: "#060b16" }}>
      <CinemaPhotoBackdrop asset={bgAsset} mood={mood} />
      <EditorialTopHeader kicker={beat.chapter} headline={beat.headline} isShort={isShort} mood={mood} />
      <AbsoluteFill
        style={{
          alignItems: "center",
          justifyContent: "center",
          padding: isShort ? "240px 56px 260px" : "180px 150px 140px",
        }}
      >
        <div
          style={{
            width: "100%",
            maxWidth: isShort ? 940 : 1280,
            backgroundColor: "rgba(10, 17, 32, 0.86)",
            border: "1px solid rgba(255,255,255,0.14)",
            borderRadius: 20,
            padding: isShort ? "42px 38px" : "46px 56px",
            boxShadow: "0 32px 80px rgba(0,0,0,0.72)",
            display: "flex",
            flexDirection: "column",
            gap: isShort ? 34 : 30,
          }}
        >
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              borderBottom: "1px solid rgba(255,255,255,0.12)",
              paddingBottom: 14,
              fontFamily: "Inter, system-ui, sans-serif",
              fontWeight: 800,
              fontSize: isShort ? 22 : 20,
              letterSpacing: "0.12em",
              color: "#94A3B8",
            }}
          >
            <span>VERIFIED DATA COMPARISON</span>
            <span style={{ color: "#F5C438" }}>WORLD TALK BRIEF</span>
          </div>
          {bars.map((bar, idx) => {
            const delay = 6 + idx * 9;
            const p = interpolate(frame, [delay, delay + 22], [0, 1], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
            });
            const eased = 1 - Math.pow(1 - p, 3);
            const pct = Math.max(12, Math.min(100, (Math.abs(bar.value) / maxVal) * 100)) * eased;
            const barCol = bar.accent || idx === 0 ? accent : "#38BDF8";
            return (
              <div key={idx} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "baseline",
                    fontFamily: "Inter, system-ui, sans-serif",
                  }}
                >
                  <span style={{ color: "#E2E8F0", fontWeight: 800, fontSize: isShort ? 32 : 28 }}>
                    {bar.label}
                  </span>
                  <span
                    style={{
                      color: bar.accent || idx === 0 ? "#F5C438" : "#FFFFFF",
                      fontWeight: 900,
                      fontSize: isShort ? 48 : 44,
                      letterSpacing: "-0.02em",
                    }}
                  >
                    {bar.display}
                  </span>
                </div>
                <div
                  style={{
                    width: "100%",
                    height: isShort ? 30 : 28,
                    backgroundColor: "rgba(255,255,255,0.09)",
                    borderRadius: 10,
                    overflow: "hidden",
                  }}
                >
                  <div
                    style={{
                      width: `${pct}%`,
                      height: "100%",
                      background: `linear-gradient(90deg, ${barCol} 0%, #F5C438 100%)`,
                      borderRadius: 10,
                      boxShadow: `0 0 24px ${barCol}88`,
                    }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
