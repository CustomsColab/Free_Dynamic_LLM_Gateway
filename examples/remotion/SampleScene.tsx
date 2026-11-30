// A hand-written reference scene (what a good model answer looks like). Copy to src/DynamicScene.tsx to test your setup.
import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig, interpolate, spring, Easing } from "remotion";
import { Person } from "./People";
import { VillageWorld, BanyanTree } from "./World";

export const DynamicScene: React.FC = () => {
  const frame = useCurrentFrame();
  const { durationInFrames: D, fps } = useVideoConfig();
  const a1 = D * 0.33, a2 = D * 0.66;
  // walking speed eases to 0 in act 3 (he reaches the banyan tree and rests)
  const speed = interpolate(frame, [a2 - 20, a2 + 30], [4.5, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
  let scroll = 0;
  for (let i = 0; i < frame; i++) scroll += interpolate(i, [a2 - 20, a2 + 30], [4.5, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
  const walking = speed > 0.2;
  const treeX = interpolate(frame, [a1, a2 + 30], [1700, 980], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const caption = frame < a1 ? "Grandpa takes his morning walk along the village road." : frame < a2 ? "The sun is getting hot. He looks for some shade." : "A big banyan tree! Rest, and drink water to stay healthy.";
  const capIn = spring({ frame: frame % Math.max(1, Math.round(D / 3)), fps, config: { damping: 14 } });
  return (
    <AbsoluteFill>
      <svg width="1280" height="720" viewBox="0 0 1280 720">
        <VillageWorld frame={frame} scroll={scroll} />
        {frame > a1 ? <BanyanTree x={treeX} y={640} scale={0.9} frame={frame} /> : null}
        <Person kind="elder" x={420} y={655} scale={1.35} walk={walking ? frame * 0.22 : undefined} mouth={frame > a2 ? "open" : "smile"} frame={frame} />
        <rect x={0} y={0} width={1280} height={64} fill="rgba(15,23,42,0.78)" />
        <text x={32} y={42} fontSize={30} fontWeight={800} fill="#FFD166" fontFamily="sans-serif">A Walk in the Village</text>
        <rect x={140} y={640 + (1 - capIn) * 80} width={1000} height={56} rx={12} fill="rgba(15,23,42,0.82)" />
        <text x={640} y={677 + (1 - capIn) * 80} textAnchor="middle" fontSize={26} fill="#F8F9FA" fontFamily="sans-serif">{caption}</text>
      </svg>
    </AbsoluteFill>
  );
};
