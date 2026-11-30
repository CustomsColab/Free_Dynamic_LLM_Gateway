// src/Root.tsx - the video length is a PROP (seconds), so the same project renders 6 s, 15 s or 30 s and
// `useVideoConfig().durationInFrames` inside DynamicScene is always the real length (acts = 0-33 %, 33-66 %, 66-100 %).
//   npx remotion render EducationalScene out.mp4 --props='{"seconds":15}'
import React from "react";
import { Composition } from "remotion";
import { DynamicScene } from "./DynamicScene";

export type SceneProps = { seconds: number };

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="EducationalScene"
      component={DynamicScene}
      durationInFrames={450}                                   // default 15 s, replaced by calculateMetadata
      fps={30}
      width={1280}
      height={720}
      defaultProps={{ seconds: 15 } satisfies SceneProps}
      calculateMetadata={({ props }) => ({ durationInFrames: Math.max(30, Math.round((props as SceneProps).seconds * 30)) })}
    />
  );
};
