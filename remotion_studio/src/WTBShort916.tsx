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
  CinemaFrameOverlay,
  CinemaPhotoBackdrop,
  TimelineTrackOverlay,
  moodAccent,
} from "./SceneComponents";
import { DocumentaryProps, RemotionBeat, StoryMood } from "./types";

const ShortBeatView: React.FC<{ beat: RemotionBeat; idx: number; mood?: StoryMood }> = ({ beat, idx, mood }) => {
  const frame = useCurrentFrame();
  const fadeIn = idx === 0 ? 1 : interpolate(frame, [0, 4], [0.35, 1], { extrapolateRight: "clamp" });
  const punchScale = interpolate(frame, [0, 6], [idx === 0 ? 1.07 : 1.032, 1.0], { extrapolateRight: "clamp" });
  const firstAsset = beat.assets?.[0];

  const usePolaroidGlobe = beat.sceneType === "polaroid_globe";

  return (
    <AbsoluteFill style={{ opacity: fadeIn, transform: `scale(${punchScale})`, backgroundColor: "#040812" }}>
      {beat.sceneType === "outro" ? (
        <AbsoluteFill>
          <Globe3D places={beat.places || []} isShort={true} globeImage={beat.globeImage} />
          <div
            style={{
              position: "absolute",
              top: "12%",
              left: 48,
              right: 48,
              textAlign: "center",
              fontFamily: "Inter, system-ui, sans-serif",
              fontWeight: 900,
              fontSize: 64,
              lineHeight: 1.15,
              color: "#FFFFFF",
              textShadow: "0 6px 24px rgba(0,0,0,0.92)",
            }}
          >
            <div>How it unfolded</div>
            <div style={{ color: "#F5C438" }}>Why it matters</div>
          </div>
          <div
            style={{
              position: "absolute",
              bottom: "32%",
              left: "50%",
              transform: "translateX(-50%)",
              backgroundColor: "#DC2626",
              color: "#FFFFFF",
              fontFamily: "Inter, system-ui, sans-serif",
              fontWeight: 900,
              fontSize: 38,
              padding: "16px 42px",
              borderRadius: 16,
              whiteSpace: "nowrap",
              boxShadow: "0 16px 42px rgba(220,38,38,0.55)",
            }}
          >
            + SUBSCRIBE • WTB
          </div>
        </AbsoluteFill>
      ) : beat.sceneType === "timeline_track" ? (
        <AbsoluteFill>
          <CinemaPhotoBackdrop asset={firstAsset} mood={mood} />
          <TimelineTrackOverlay headline={beat.headline} years={beat.years || []} isShort={true} />
        </AbsoluteFill>
      ) : beat.sceneType === "actor_split" ? (
        <AbsoluteFill>
          <CinemaPhotoBackdrop asset={firstAsset} mood={mood} />
          <ActorStackOverlay kicker={beat.chapter} actors={beat.actors || []} isShort={true} />
        </AbsoluteFill>
      ) : beat.sceneType === "polaroid_collage" && (beat.assets?.length || 0) >= 2 ? (
        <AbsoluteFill>
          <CinemaPhotoBackdrop asset={firstAsset} mood={mood} />
          <PolaroidCollage3D assets={beat.assets} fallbackCaption={beat.headline} isShort={true} />
        </AbsoluteFill>
      ) : beat.sceneType === "stat_chart" ? (
        <StatChart3D beat={beat} isShort={true} mood={mood} />
      ) : beat.sceneType === "document_highlight" ? (
        <DocumentHighlight3D beat={beat} isShort={true} mood={mood} />
      ) : beat.sceneType === "step_chain" ? (
        <StepChain3D beat={beat} isShort={true} mood={mood} />
      ) : usePolaroidGlobe ? (
        <AbsoluteFill>
          <Globe3D places={beat.places || []} isShort={true} globeImage={beat.globeImage} />
          {firstAsset ? (
            <PolaroidCard3D
              asset={firstAsset}
              caption={beat.headline || beat.chapter}
              isShort={true}
              tiltDeg={idx % 2 === 0 ? -2.4 : 2.1}
              delayFrames={idx === 0 ? 4 : 3}
            />
          ) : (
            <EditorialTopHeader kicker={beat.chapter} headline={beat.headline} isShort={true} mood={mood} />
          )}
        </AbsoluteFill>
      ) : firstAsset ? (
        <BrollCinemaScene beat={beat} isShort={true} mood={mood} />
      ) : (
        <AbsoluteFill>
          <CinemaPhotoBackdrop asset={firstAsset} mood={mood} />
          <EditorialTopHeader kicker={beat.chapter} headline={beat.headline} isShort={true} mood={mood} />
        </AbsoluteFill>
      )}

      {beat.stat && !usePolaroidGlobe && !["document_highlight", "timeline_track", "actor_split", "polaroid_collage", "stat_chart"].includes(beat.sceneType) && (
        <StatImpactOverlay
          display={beat.stat.display}
          label={beat.stat.label}
          kicker={beat.chapter}
          isShort={true}
        />
      )}

      <OrangeSubtitles captions={beat.captions || []} isShort={true} />
    </AbsoluteFill>
  );
};

export const WTBShort916: React.FC<DocumentaryProps> = ({ beats = [], mood = "briefing" }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const barCol = moodAccent(mood);
  let cursor = 0;

  return (
    <AbsoluteFill style={{ backgroundColor: "#040812" }}>
      {beats.map((beat, idx) => {
        const dur = Math.max(15, beat.durationInFrames || 90);
        const from = cursor;
        cursor += dur;
        return (
          <Sequence key={beat.id || idx} from={from} durationInFrames={dur}>
            <ShortBeatView beat={beat} idx={idx} mood={mood} />
          </Sequence>
        );
      })}
      <CinemaFrameOverlay isShort={true} />
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          height: 8,
          width: `${Math.min(100, (frame / Math.max(1, durationInFrames)) * 100)}%`,
          backgroundColor: barCol,
        }}
      />
    </AbsoluteFill>
  );
};
