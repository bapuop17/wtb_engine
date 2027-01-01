export interface WordTiming {
  text: string;
  start: number;
  end: number;
}

export interface CaptionChunk {
  start: number;
  end: number;
  show_until?: number;
  words: WordTiming[];
}

export interface MediaAsset {
  src: string;
  kind: "photo" | "footage";
  label?: string;
  facePos?: string;
}

export interface GeoPlace {
  name: string;
  lat: number;
  lon: number;
}

export interface StatFigure {
  display: string;
  label: string;
}

export interface CompareBar {
  label: string;
  value: number;
  display: string;
  accent?: boolean;
}

export type StoryMood = "conflict" | "economy" | "tech" | "history" | "briefing";

export interface RemotionBeat {
  id: string;
  chapter: string;
  headline: string;
  narration: string;
  duration: number;
  durationInFrames: number;
  sceneType:
    | "polaroid_globe"
    | "polaroid_collage"
    | "broll_cinema"
    | "step_chain"
    | "document_highlight"
    | "timeline_track"
    | "actor_split"
    | "stat_impact"
    | "stat_chart"
    | "outro";
  isOutro?: boolean;
  isColdOpen?: boolean;
  assets: MediaAsset[];
  places: GeoPlace[];
  globeImage?: string | null;
  stat?: StatFigure | null;
  quote?: string;
  steps?: string[];
  years?: string[];
  actors?: string[];
  captions: CaptionChunk[];
  vehicle?: string;
  compareBars?: CompareBar[];
  highlightPhrase?: string;
  markerFocus?: boolean;
}

export interface DocumentaryProps {
  title: string;
  channelName: string;
  fps: number;
  isShort: boolean;
  mood?: StoryMood;
  beats: RemotionBeat[];
}
