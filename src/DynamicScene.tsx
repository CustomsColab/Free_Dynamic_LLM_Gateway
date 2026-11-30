import React from 'react';
import { AbsoluteFill, useCurrentFrame, interpolate } from 'remotion';

export const DynamicScene: React.FC = () => {
  const frame = useCurrentFrame();
  const opacity = interpolate(frame, [0, 30], [0, 1], { extrapolateRight: 'clamp' });

  return (
    <AbsoluteFill style={{ backgroundColor: '#0f172a', justifyContent: 'center', alignItems: 'center' }}>
      <svg width="1280" height="720" viewBox="0 0 1280 720">
        <g opacity={opacity}>
          <text x="640" y="330" fill="#38bdf8" fontSize="54" fontWeight="bold" textAnchor="middle" fontFamily="sans-serif">
            VidyaChitra AI
          </text>
          <text x="640" y="395" fill="#e2e8f0" fontSize="28" textAnchor="middle" fontFamily="sans-serif">
            Enter a science or math topic to generate an educational animation
          </text>
        </g>
      </svg>
    </AbsoluteFill>
  );
};
