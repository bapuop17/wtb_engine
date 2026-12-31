import React from "react";
import { Composition, registerRoot } from "remotion";
import { WTBLong169 } from "./WTBLong169";
import { WTBShort916 } from "./WTBShort916";
import { DocumentaryProps } from "./types";

const defaultLongProps: DocumentaryProps = {
  title: "World Talk Brief",
  channelName: "World Talk Brief",
  fps: 30,
  isShort: false,
  beats: [],
};

const defaultShortProps: DocumentaryProps = {
  title: "World Talk Brief Short",
  channelName: "World Talk Brief",
  fps: 30,
  isShort: true,
  beats: [],
};

const calcDur = (props: any) => {
  const fps = Number(props?.fps) || 30;
  const beats = Array.isArray(props?.beats) ? props.beats : [];
  const totalFrames = beats.reduce(
    (acc: number, b: any) => acc + Math.max(15, Number(b?.durationInFrames) || Math.round((Number(b?.duration) || 5) * fps)),
    0
  );
  return { durationInFrames: Math.max(fps, totalFrames), fps };
};

const Root: React.FC = () => {
  return (
    <>
      <Composition
        id="WTBLong169"
        component={WTBLong169 as React.FC<any>}
        durationInFrames={30 * 60}
        fps={30}
        width={1920}
        height={1080}
        defaultProps={defaultLongProps}
        calculateMetadata={({ props }) => calcDur(props)}
      />
      <Composition
        id="WTBShort916"
        component={WTBShort916 as React.FC<any>}
        durationInFrames={30 * 45}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={defaultShortProps}
        calculateMetadata={({ props }) => calcDur(props)}
      />
      <Composition
        id="WTBDocumentary"
        component={WTBLong169 as React.FC<any>}
        durationInFrames={30 * 60}
        fps={30}
        width={1920}
        height={1080}
        defaultProps={defaultLongProps}
        calculateMetadata={({ props }) => calcDur(props)}
      />
    </>
  );
};

registerRoot(Root);
