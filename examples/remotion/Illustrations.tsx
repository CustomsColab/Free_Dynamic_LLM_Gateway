// Illustrations.tsx - ready-made, self-contained SVG artwork for Remotion scenes (no imports except React).
// Each component returns a <g> you can place inside your <svg>: <Germ x={300} y={200} scale={1.2} frame={frame} />
// `frame` (optional) drives the wiggle / shimmer so the art is alive. Drop this file in src/ next to your scene.
// Hands and people are hard to draw well by code: add unDraw / Storyset / OpenMoji SVGs here as extra components
// (same pattern) and list their names in make_animation(components=[...]).
import React from "react";

type P = { x?: number; y?: number; scale?: number; rotate?: number; opacity?: number; frame?: number };
const place = ({ x = 0, y = 0, scale = 1, rotate = 0 }: P) => `translate(${x} ${y}) rotate(${rotate}) scale(${scale})`;

/** Spiky germ with eyes and cilia. ~120px across at scale 1. `color` = body colour. */
export const Germ: React.FC<P & { color?: string }> = (p) => {
  const f = p.frame ?? 0;
  const c = p.color ?? "#8BC34A";
  const gid = "germBody" + c.replace("#", "");          // unique per colour, so two germs can differ
  const spikes = Array.from({ length: 14 }, (_, i) => {
    const a = (i / 14) * Math.PI * 2;
    const len = 18 + 5 * Math.sin(f * 0.25 + i);
    return { x1: Math.cos(a) * 44, y1: Math.sin(a) * 44, x2: Math.cos(a) * (44 + len), y2: Math.sin(a) * (44 + len) };
  });
  const blink = Math.sin(f * 0.13) > 0.93 ? 0.15 : 1;
  return (
    <g transform={place(p)} opacity={p.opacity ?? 1}>
      <defs>
        <radialGradient id={gid} cx="35%" cy="30%" r="80%">
          <stop offset="0%" stopColor="#E6F7B8" />
          <stop offset="55%" stopColor={c} />
          <stop offset="100%" stopColor="#3E6B16" />
        </radialGradient>
      </defs>
      {spikes.map((s, i) => (
        <g key={i}>
          <line x1={s.x1} y1={s.y1} x2={s.x2} y2={s.y2} stroke="#3E6B16" strokeWidth={5} strokeLinecap="round" />
          <circle cx={s.x2} cy={s.y2} r={5.5} fill="#C5E27A" stroke="#3E6B16" strokeWidth={2} />
        </g>
      ))}
      <circle r={46} fill={`url(#${gid})`} stroke="#3E6B16" strokeWidth={3} />
      <ellipse cx={-14} cy={-18} rx={13} ry={7} fill="#fff" opacity={0.35} transform="rotate(-25 -14 -18)" />
      <g transform={`scale(1 ${blink})`}>
        <ellipse cx={-15} cy={-4} rx={9} ry={11} fill="#fff" stroke="#243B10" strokeWidth={2} />
        <ellipse cx={15} cy={-4} rx={9} ry={11} fill="#fff" stroke="#243B10" strokeWidth={2} />
        <circle cx={-13 + 2 * Math.sin(f * 0.1)} cy={-3} r={4.5} fill="#1B2A0B" />
        <circle cx={17 + 2 * Math.sin(f * 0.1)} cy={-3} r={4.5} fill="#1B2A0B" />
      </g>
      <path d="M -14 20 Q 0 32 14 20" fill="none" stroke="#243B10" strokeWidth={3.5} strokeLinecap="round" />
    </g>
  );
};

/** Glossy translucent soap bubble with specular highlights and a rainbow rim. ~100px at scale 1. */
export const Bubble: React.FC<P> = (p) => {
  const f = p.frame ?? 0;
  const wob = 1 + 0.03 * Math.sin(f * 0.2 + (p.x ?? 0));
  return (
    <g transform={`${place(p)} scale(${wob} ${2 - wob})`} opacity={p.opacity ?? 1}>
      <defs>
        <radialGradient id="bubFill" cx="50%" cy="50%" r="50%">
          <stop offset="70%" stopColor="#BDEBFF" stopOpacity={0.05} />
          <stop offset="100%" stopColor="#7FD3FF" stopOpacity={0.55} />
        </radialGradient>
        <linearGradient id="bubRim" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#FFFFFF" />
          <stop offset="35%" stopColor="#FF9AD5" />
          <stop offset="65%" stopColor="#9AF0FF" />
          <stop offset="100%" stopColor="#FFF59A" />
        </linearGradient>
      </defs>
      <circle r={50} fill="url(#bubFill)" stroke="url(#bubRim)" strokeWidth={3} />
      <path d="M -30 -22 A 38 38 0 0 1 -6 -40" fill="none" stroke="#fff" strokeWidth={6} strokeLinecap="round" opacity={0.9} />
      <circle cx={26} cy={26} r={5} fill="#fff" opacity={0.7} />
    </g>
  );
};

/** Chrome water tap with handle; `open` (0..1) turns the handle. The spout opening is at (x + 135*scale, y - 33*scale):
 *  put <Water> there. ~220px wide. */
export const Faucet: React.FC<P & { open?: number }> = (p) => {
  const o = p.open ?? 0;
  return (
    <g transform={place(p)} opacity={p.opacity ?? 1}>
      <defs>
        <linearGradient id="chrome" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#F5F7FA" />
          <stop offset="35%" stopColor="#AEB8C4" />
          <stop offset="60%" stopColor="#E8EDF2" />
          <stop offset="100%" stopColor="#7C8794" />
        </linearGradient>
      </defs>
      <rect x={-20} y={-10} width={40} height={90} rx={8} fill="url(#chrome)" stroke="#5B6672" strokeWidth={2.5} />
      <path d="M 0 -10 L 0 -60 Q 0 -100 40 -100 L 120 -100 Q 150 -100 150 -70 L 150 -40 L 120 -40 L 120 -62 Q 120 -70 110 -70 L 40 -70 Q 30 -70 30 -60 L 30 -10 Z"
            fill="url(#chrome)" stroke="#5B6672" strokeWidth={2.5} strokeLinejoin="round" />
      <rect x={112} y={-42} width={46} height={18} rx={6} fill="url(#chrome)" stroke="#5B6672" strokeWidth={2.5} />
      <g transform={`translate(15 -100) rotate(${-o * 70})`}>
        <rect x={-8} y={-26} width={16} height={26} fill="url(#chrome)" stroke="#5B6672" strokeWidth={2} />
        <rect x={-34} y={-38} width={68} height={16} rx={8} fill="#E94F64" stroke="#8C2434" strokeWidth={2.5} />
      </g>
      <path d="M 8 -2 L 8 -58" stroke="#fff" strokeWidth={4} opacity={0.6} strokeLinecap="round" />
    </g>
  );
};

/** Flowing water stream falling from (0,0) down `length` px with moving highlights + droplets. */
export const Water: React.FC<P & { length?: number; width?: number }> = (p) => {
  const f = p.frame ?? 0;
  const L = p.length ?? 300;
  const W = p.width ?? 34;
  return (
    <g transform={place(p)} opacity={p.opacity ?? 1}>
      <defs>
        <linearGradient id="water" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0%" stopColor="#4FC3F7" />
          <stop offset="45%" stopColor="#B3E9FF" />
          <stop offset="100%" stopColor="#1E88E5" />
        </linearGradient>
      </defs>
      <path d={`M ${-W / 2} 0 C ${-W / 2 - 6} ${L * 0.4} ${-W / 2 + 6} ${L * 0.7} ${-W / 2 - 4} ${L} L ${W / 2 + 4} ${L} C ${W / 2 - 6} ${L * 0.7} ${W / 2 + 6} ${L * 0.4} ${W / 2} 0 Z`}
            fill="url(#water)" opacity={0.92} />
      {[0, 1, 2, 3].map((i) => {
        const y = ((f * 9 + i * L * 0.27) % L);
        return <ellipse key={i} cx={-W * 0.15} cy={y} rx={3.5} ry={18} fill="#fff" opacity={0.55} />;
      })}
      {[0, 1, 2, 3, 4].map((i) => (
        <circle key={i} cx={Math.sin(i * 3.1) * W * 0.9} cy={L + 6 + ((f * 4 + i * 11) % 30)} r={3 + (i % 3)} fill="#7FD3FF" opacity={0.8} />
      ))}
    </g>
  );
};

/** Pulsing green 'done' badge with checkmark. ~120px at scale 1. `progress` 0..1 draws the tick on. */
export const CheckBadge: React.FC<P & { progress?: number }> = (p) => {
  const f = p.frame ?? 0;
  const t = p.progress ?? 1;
  return (
    <g transform={place(p)} opacity={p.opacity ?? 1}>
      <defs>
        <radialGradient id="badge" cx="35%" cy="30%" r="80%">
          <stop offset="0%" stopColor="#9CF5C8" />
          <stop offset="100%" stopColor="#0FA36B" />
        </radialGradient>
      </defs>
      <circle r={62 + 3 * Math.sin(f * 0.2)} fill="#06D6A0" opacity={0.25} />
      <circle r={50} fill="url(#badge)" stroke="#fff" strokeWidth={4} />
      <path d="M -22 2 L -6 18 L 24 -16" fill="none" stroke="#fff" strokeWidth={10} strokeLinecap="round" strokeLinejoin="round"
            strokeDasharray={80} strokeDashoffset={80 * (1 - t)} />
    </g>
  );
};

/** Four-point sparkle for 'clean / success' moments. */
export const Sparkle: React.FC<P & { color?: string }> = (p) => {
  const f = p.frame ?? 0;
  const s = 0.7 + 0.3 * Math.sin(f * 0.3 + (p.x ?? 0));
  return (
    <g transform={`${place(p)} scale(${s}) rotate(${f * 2})`} opacity={p.opacity ?? 1}>
      <path d="M 0 -22 Q 3 -3 22 0 Q 3 3 0 22 Q -3 3 -22 0 Q -3 -3 0 -22 Z" fill={p.color ?? "#FFE066"} stroke="#fff" strokeWidth={1.5} />
    </g>
  );
};

export const ILLUSTRATION_NAMES = ["Germ", "Bubble", "Faucet", "Water", "CheckBadge", "Sparkle"];
