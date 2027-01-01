import React from "react";
import { AbsoluteFill, Sequence, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { Globe3D } from "./Globe3D";
import {
  ActorStackOverlay,
  BrollCinemaScene,
  DocumentHighlight3D,
  EditorialTopHeader,
  OrangeSubtitles,
  PolaroidCard3D,
  PolaroidCollage3D,
  StatImpactOverlay,
  StatChart3D,
  StepChain3D,
  ChapterBannerRibbon,
  CinemaFrameOverlay,
  CinemaPhotoBackdrop,
  TimelineTrackOverlay,
  moodAccent,
} from "./SceneComponents";
import { DocumentaryProps, RemotionBeat, StoryMood } from "./types";

const LongBeatView: React.FC<{ beat: RemotionBeat; idx: number; mood?: StoryMood; newChapterNum?: number }> = ({ beat, idx, mood, newChapterNum }) => {
  const frame = useCurrentFrame();
  const fadeIn = idx === 0 ? 1 : interpolate(frame, [0, 5], [0.25, 1], { extrapolateRight: "clamp" });
  const punchScale = interpolate(frame, [0, 8], [idx === 0 ? 1.06 : 1.028, 1.0], { extrapolateRight: "clamp" });
  const firstAsset = beat.assets?.[0];

  return (
    <AbsoluteFill style={{ opacity: fadeIn, transform: `scale(${punchScale})`, backgroundColor: "#050a14" }}>
      {beat.sceneType === "polaroid_collage" && (beat.assets?.length || 0) >= 2 ? (
        <AbsoluteFill>
          <CinemaPhotoBackdrop asset={firstAsset} mood={mood} />
          <EditorialTopHeader kicker={beat.chapter} headline={beat.headline} isShort={false} mood={mood} />
          <PolaroidCollage3D assets={beat.assets} fallbackCaption={beat.headline} isShort={false} />
        </AbsoluteFill>
      ) : beat.sceneType === "polaroid_globe" ? (
        <AbsoluteFill>
          <Globe3D places={beat.places || []} isShort={false} shiftLeft={Boolean(firstAsset)} globeImage={beat.globeImage} />
          <EditorialTopHeader kicker={beat.chapter} headline={beat.headline} isShort={false} mood={mood} />
          {firstAsset && (
            <PolaroidCard3D
              asset={firstAsset}
              caption={beat.headline || beat.chapter}
              isShort={false}
              tiltDeg={idx % 2 === 0 ? -2.2 : 2.0}
              delayFrames={6}
            />
          )}
        </AbsoluteFill>
      ) : beat.sceneType === "timeline_track" ? (
        <AbsoluteFill>
          <CinemaPhotoBackdrop asset={firstAsset} mood={mood} />
          <TimelineTrackOverlay headline={beat.headline} years={beat.years || []} isShort={false} />
        </AbsoluteFill>
      ) : beat.sceneType === "actor_split" ? (
        <AbsoluteFill>
          <CinemaPhotoBackdrop asset={firstAsset} mood={mood} />
          <ActorStackOverlay kicker={beat.chapter} actors={beat.actors || []} isShort={false} />
          {firstAsset && (
            <PolaroidCard3D asset={firstAsset} caption={beat.headline} isShort={false} tiltDeg={2.2} delayFrames={8} />
          )}
        </AbsoluteFill>
      ) : beat.sceneType === "step_chain" ? (
        <StepChain3D beat={beat} isShort={false} mood={mood} />
      ) : beat.sceneType === "stat_chart" ? (
        <StatChart3D beat={beat} isShort={false} mood={mood} />
      ) : beat.sceneType === "document_highlight" ? (
        <DocumentHighlight3D beat={beat} isShort={false} mood={mood} />
      ) : beat.sceneType === "outro" ? (
        <AbsoluteFill>
          <Globe3D places={beat.places || []} isShort={false} shiftLeft={false} globeImage={beat.globeImage} />
          <AbsoluteFill
            style={{
              alignItems: "center",
              justifyContent: "center",
              background: "radial-gradient(circle, rgba(5,10,20,0.35) 0%, rgba(5,10,20,0.82) 100%)",
            }}
          >
            <div
              style={{
                backgroundColor: "#DC2626",
                color: "#FFFFFF",
                fontFamily: "Inter, system-ui, sans-serif",
                fontWeight: 900,
                fontSize: 42,
                padding: "18px 46px",
                borderRadius: 16,
                boxShadow: "0 18px 48px rgba(220,38,38,0.55)",
              }}
            >
              + SUBSCRIBE • WORLD TALK BRIEF
            </div>
          </AbsoluteFill>
        </AbsoluteFill>
      ) : firstAsset ? (
        <BrollCinemaScene beat={beat} isShort={false} mood={mood} />
      ) : (
        <AbsoluteFill>
          <CinemaPhotoBackdrop asset={firstAsset} mood={mood} />
          <EditorialTopHeader kicker={beat.chapter} headline={beat.headline} isShort={false} mood={mood} />
        </AbsoluteFill>
      )}

      {beat.stat && !["polaroid_globe", "polaroid_collage", "document_highlight", "timeline_track", "actor_split", "stat_chart"].includes(beat.sceneType) && (
        <StatImpactOverlay
          display={beat.stat.display}
          label={beat.stat.label}
          kicker={beat.chapter}
          isShort={false}
        />
      )}

      {newChapterNum && newChapterNum > 1 && !beat.isOutro && (
        <ChapterBannerRibbon chapterNum={newChapterNum} title={beat.chapter} mood={mood} />
      )}
      <OrangeSubtitles captions={beat.captions || []} isShort={false} />
    </AbsoluteFill>
  );
};

export const WTBLong169: React.FC<DocumentaryProps> = ({ beats = [], mood = "briefing" }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const barCol = moodAccent(mood);
  let cursor = 0;
  let lastChap = "";
  let chapCount = 0;

  return (
    <AbsoluteFill style={{ backgroundColor: "#040812" }}>
      {beats.map((beat, idx) => {
        const dur = Math.max(15, beat.durationInFrames || 90);
        const from = cursor;
        cursor += dur;
        const ch = (beat.chapter || "").trim().toUpperCase();
        let newChapNum: number | undefined = undefined;
        if (ch && ch !== lastChap && !beat.isOutro) {
          chapCount += 1;
          lastChap = ch;
          newChapNum = chapCount;
        }
        return (
          <Sequence key={beat.id || idx} from={from} durationInFrames={dur}>
            <LongBeatView beat={beat} idx={idx} mood={mood} newChapterNum={newChapNum} />
          </Sequence>
        );
      })}
      <CinemaFrameOverlay isShort={false} />
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          height: 5,
          width: `${Math.min(100, (frame / Math.max(1, durationInFrames)) * 100)}%`,
          backgroundColor: barCol,
        }}
      />
    </AbsoluteFill>
  );
};
