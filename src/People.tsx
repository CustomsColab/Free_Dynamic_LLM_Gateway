// People.tsx - a poseable flat-style character rig: boy, girl, man, woman. Front view, feet at (0,0), standing up.
//   <Person kind="girl" x={400} y={650} scale={1.6} pose={POSES.wave} mouth="smile" frame={frame} />
// Animate by passing different `pose` numbers each frame (interpolate between poses), `walk` (radians) for walking,
// `look` (-1..1) for where the eyes point. Blinking and breathing are automatic from `frame`.
// Only imports React. Designed to be drawn by code, so it is deterministic and compiles in Remotion.
import React from "react";

export type Arm = [number, number];                       // [upper arm, forearm] degrees from straight DOWN; + = away from body, 180 = up
export type Pose = { l: Arm; r: Arm };                     // l = character's left (screen right? no: screen LEFT side is r). See note below.
// NOTE: `l` is drawn on the LEFT of the screen, `r` on the RIGHT of the screen.
export const POSES: Record<string, Pose> = {
  stand: { l: [8, 4], r: [8, 4] },
  wave: { l: [8, 4], r: [55, 168] },
  waveBoth: { l: [55, 168], r: [55, 168] },
  handsUp: { l: [125, 170], r: [125, 170] },
  point: { l: [8, 4], r: [80, 85] },
  scrub: { l: [28, -85], r: [28, -85] },                  // both hands meet in front of the belly (washing)
  hips: { l: [38, -30], r: [38, -30] },
  hold: { l: [30, -60], r: [30, -60] },
};

export const SKIN = { light: "#FFD9BC", wheat: "#EBB98F", tan: "#D49A6A", brown: "#A8714A", dark: "#704630" };
export const HAIR = { black: "#1E1A1A", brown: "#4A2E1B", auburn: "#7A3B22", blond: "#E3B857", grey: "#B9B9C2", white: "#F1F1F4" };

type Kind = "boy" | "girl" | "man" | "woman" | "elder";
type Props = {
  kind?: Kind; x?: number; y?: number; scale?: number; flip?: boolean; opacity?: number; frame?: number;
  pose?: Pose; walk?: number; mouth?: "smile" | "open" | "o" | "flat" | "sad"; look?: number;
  skin?: string; hair?: string; hairStyle?: "short" | "long" | "pigtails" | "bun" | "cap" | "elder";
  shirt?: string; pants?: string; shoes?: string;
  glasses?: boolean; stick?: boolean; moustache?: boolean;      // elder: all three default to true
};

const DIM = {
  man:   { legL: 132, torsoH: 108, sw: 46, hw: 34, headR: 33, up: 82, fo: 76, aw: 22, lw: 26, dress: false },
  woman: { legL: 124, torsoH: 100, sw: 37, hw: 33, headR: 30, up: 74, fo: 70, aw: 18, lw: 22, dress: true },
  boy:   { legL: 86,  torsoH: 74,  sw: 30, hw: 25, headR: 33, up: 52, fo: 48, aw: 16, lw: 19, dress: false },
  girl:  { legL: 84,  torsoH: 70,  sw: 27, hw: 24, headR: 32, up: 50, fo: 46, aw: 14, lw: 14, dress: true },
  elder: { legL: 120, torsoH: 100, sw: 40, hw: 31, headR: 31, up: 74, fo: 68, aw: 20, lw: 23, dress: false },
} as const;

const DEF = {
  boy:   { skin: SKIN.tan,   hair: HAIR.black, hs: "short",    shirt: "#2EC4B6", pants: "#2B4C9B", shoes: "#F5F5F5" },
  girl:  { skin: SKIN.wheat, hair: HAIR.black, hs: "pigtails", shirt: "#FF5C93", pants: "#7B5CFF", shoes: "#E94F64" },
  man:   { skin: SKIN.brown, hair: HAIR.black, hs: "short",    shirt: "#4CC9F0", pants: "#33415C", shoes: "#2B2B33" },
  woman: { skin: SKIN.tan,   hair: HAIR.brown, hs: "long",     shirt: "#FFB703", pants: "#C2185B", shoes: "#5C3A21" },
  elder: { skin: SKIN.brown, hair: HAIR.white,  hs: "elder",    shirt: "#EFE7D2", pants: "#F8F8F2", shoes: "#7A4B2A" },
} as const;

const rad = (d: number) => (d * Math.PI) / 180;
const shade = (hex: string, k: number) => {                // k<0 darker, k>0 lighter
  const n = parseInt(hex.slice(1), 16);
  const c = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((v) => Math.max(0, Math.min(255, Math.round(k < 0 ? v * (1 + k) : v + (255 - v) * k))));
  return `rgb(${c[0]},${c[1]},${c[2]})`;
};

export const Person: React.FC<Props> = (p) => {
  const kind = p.kind ?? "boy";
  const d = DIM[kind];
  const df = DEF[kind];
  const skin = p.skin ?? df.skin, hair = p.hair ?? df.hair, hs = p.hairStyle ?? df.hs;
  const shirt = p.shirt ?? df.shirt, pants = p.pants ?? df.pants, shoes = p.shoes ?? df.shoes;
  const f = p.frame ?? 0;
  const pose = p.pose ?? POSES.stand;
  const walk = p.walk;
  const id = `p${kind}${[skin, hair, shirt, pants].join("").replace(/[^a-z0-9]/gi, "").slice(0, 24)}`;
  const breathe = 1 + 0.012 * Math.sin(f * 0.12);
  const blink = Math.sin(f * 0.11 + 1) > 0.95 ? 0.12 : 1;
  const look = (p.look ?? 0) * d.headR * 0.08;
  const elder = kind === "elder";
  const glasses = p.glasses ?? elder, stick = p.stick ?? elder, moustache = p.moustache ?? elder;
  const hands: Record<number, [number, number]> = {};

  const hipY = -d.legL, shY = hipY - d.torsoH, R = d.headR;
  const neckH = kind === "man" ? 12 : 9;
  const hy = shY - neckH - R * 0.92;                         // head centre y
  const bob = walk !== undefined ? Math.abs(Math.sin(walk)) * -4 : 0;

  // limbs --------------------------------------------------------------------------------------------
  const arm = (side: -1 | 1, a: Arm) => {
    const holding = stick && side === 1;                       // right arm holds the walking stick
    const [u0, f0] = holding ? [16 + (walk !== undefined ? Math.sin(walk) * 5 : 0), 12]
      : walk !== undefined ? [8 + Math.sin(walk + (side > 0 ? 0 : Math.PI)) * 22, 12] : a;
    const sx = side * d.sw, sy = shY + 8;
    const ex = sx + side * Math.sin(rad(u0)) * d.up, ey = sy + Math.cos(rad(u0)) * d.up;
    const hx = ex + side * Math.sin(rad(f0)) * d.fo, hyy = ey + Math.cos(rad(f0)) * d.fo;
    const sleeve = shade(shirt, -0.08);
    hands[side] = [hx, hyy];
    return (
      <g key={side}>
        <line x1={sx} y1={sy} x2={ex} y2={ey} stroke={sleeve} strokeWidth={d.aw + 4} strokeLinecap="round" />
        <line x1={ex} y1={ey} x2={hx} y2={hyy} stroke={`url(#${id}skin)`} strokeWidth={d.aw - 2} strokeLinecap="round" />
        <circle cx={sx} cy={sy} r={(d.aw + 4) / 2 + 1} fill={sleeve} />
        <circle cx={hx} cy={hyy} r={(d.aw - 2) / 2 + 3} fill={`url(#${id}skin)`} />
        <ellipse cx={hx + side * 2} cy={hyy + 2} rx={(d.aw - 2) / 2 + 1} ry={2.5} fill={shade(skin, -0.18)} opacity={0.35} />
      </g>
    );
  };
  const leg = (side: -1 | 1) => {
    const sw = walk !== undefined ? Math.sin(walk + (side > 0 ? Math.PI : 0)) * 16 : 0;
    const lift = walk !== undefined ? Math.max(0, Math.sin(walk + (side > 0 ? Math.PI : 0))) * -7 : 0;
    const x0 = side * d.hw * 0.45, x1 = side * d.hw * 0.5 + sw, y1 = -9 + lift;
    const lc = d.dress ? `url(#${id}skin)` : pants;
    return (
      <g key={side}>
        <line x1={x0} y1={hipY} x2={x1} y2={y1} stroke={lc} strokeWidth={d.lw} strokeLinecap="round" />
        <ellipse cx={x1 + side * 3} cy={y1 + 6} rx={d.lw * 0.75} ry={8} fill={shoes} />
        <ellipse cx={x1 + side * 3} cy={y1 + 3} rx={d.lw * 0.55} ry={3} fill="#fff" opacity={0.25} />
      </g>
    );
  };

  // clothes ------------------------------------------------------------------------------------------
  const torso = d.dress ? (
    <g>
      <path d={`M ${-d.sw + 5} ${shY + 2} Q ${-d.sw} ${shY} ${-d.sw + 1} ${shY + 16} L ${-d.hw + 2} ${hipY - 8} L ${-d.hw - 20} ${hipY + d.legL * 0.52}
                Q 0 ${hipY + d.legL * 0.6} ${d.hw + 20} ${hipY + d.legL * 0.52} L ${d.hw - 2} ${hipY - 8} L ${d.sw - 1} ${shY + 16} Q ${d.sw} ${shY} ${d.sw - 5} ${shY + 2} Z`}
            fill={`url(#${id}shirt)`} stroke={shade(shirt, -0.35)} strokeWidth={2} strokeLinejoin="round" />
      <path d={`M ${-d.hw - 14} ${hipY + d.legL * 0.46} Q 0 ${hipY + d.legL * 0.54} ${d.hw + 14} ${hipY + d.legL * 0.46}`} fill="none" stroke={shade(shirt, 0.5)} strokeWidth={4} opacity={0.6} />
      <rect x={-d.hw + 1} y={hipY - 16} width={d.hw * 2 - 2} height={7} rx={3} fill={shade(shirt, -0.25)} />
    </g>
  ) : (
    <g>
      <path d={`M ${-d.sw + 5} ${shY + 2} Q ${-d.sw} ${shY} ${-d.sw + 1} ${shY + 16} L ${-d.hw} ${hipY + 2} L ${d.hw} ${hipY + 2} L ${d.sw - 1} ${shY + 16} Q ${d.sw} ${shY} ${d.sw - 5} ${shY + 2} Z`}
            fill={`url(#${id}shirt)`} stroke={shade(shirt, -0.35)} strokeWidth={2} strokeLinejoin="round" />
      <rect x={-d.hw - 1} y={hipY - 6} width={d.hw * 2 + 2} height={16} rx={5} fill={pants} />
      <rect x={-6} y={hipY - 2} width={12} height={6} rx={2} fill={shade(pants, 0.35)} />
    </g>
  );

  const armEls = [arm(-1, pose.l), arm(1, pose.r)];
  const stickLift = walk !== undefined ? Math.max(0, Math.sin(walk + Math.PI / 2)) * -5 : 0;
  const stickEl = stick && hands[1] ? (() => {
    const [hx, hyy] = hands[1];
    const tipX = hx + 9, tipY = -2 + stickLift;
    return (
      <g>
        <line x1={hx - 1} y1={hyy - 18} x2={tipX} y2={tipY} stroke="#8A5A2B" strokeWidth={7.5} strokeLinecap="round" />
        <line x1={hx - 3} y1={hyy - 18} x2={tipX - 2} y2={tipY} stroke="#C58B4E" strokeWidth={2.5} strokeLinecap="round" opacity={0.8} />
        <path d={`M ${hx - 1} ${hyy - 18} Q ${hx - 1} ${hyy - 34} ${hx - 14} ${hyy - 31}`} fill="none" stroke="#8A5A2B" strokeWidth={7.5} strokeLinecap="round" />
        <circle cx={tipX} cy={tipY + 1} r={4.2} fill="#3B2A1A" />
        <circle cx={hx} cy={hyy} r={(d.aw - 2) / 2 + 3} fill={`url(#${id}skin)`} />
      </g>
    );
  })() : null;

  // face ---------------------------------------------------------------------------------------------
  const ex = R * 0.4, ey = hy + R * 0.06;
  const mouth = p.mouth ?? "smile", my = hy + R * 0.52, mw = R * 0.36;
  const mouthEl =
    mouth === "open" ? (<g><path d={`M ${-mw} ${my} Q 0 ${my + R * 0.62} ${mw} ${my} Z`} fill="#7A1F2B" /><path d={`M ${-mw * 0.6} ${my + R * 0.3} Q 0 ${my + R * 0.5} ${mw * 0.6} ${my + R * 0.3} Q 0 ${my + R * 0.22} ${-mw * 0.6} ${my + R * 0.3}`} fill="#FF7A8A" /></g>)
    : mouth === "o" ? <ellipse cx={0} cy={my + 3} rx={R * 0.1} ry={R * 0.14} fill="#7A1F2B" />
    : mouth === "flat" ? <path d={`M ${-mw * 0.7} ${my + 2} L ${mw * 0.7} ${my + 2}`} stroke="#7A1F2B" strokeWidth={3} strokeLinecap="round" />
    : mouth === "sad" ? <path d={`M ${-mw} ${my + 8} Q 0 ${my - 4} ${mw} ${my + 8}`} fill="none" stroke="#7A1F2B" strokeWidth={3.2} strokeLinecap="round" />
    : <path d={`M ${-mw} ${my - 1} Q 0 ${my + R * 0.34} ${mw} ${my - 1}`} fill="none" stroke="#7A1F2B" strokeWidth={3.2} strokeLinecap="round" />;
  const kid = kind === "boy" || kind === "girl";

  const cap = `M ${-R - 2} ${hy + 4} Q ${-R - 6} ${hy - R - 8} 0 ${hy - R - 7} Q ${R + 6} ${hy - R - 8} ${R + 2} ${hy + 4} Q ${R * 0.7} ${hy - R * 0.5} ${R * 0.1} ${hy - R * 0.62} Q ${-R * 0.55} ${hy - R * 0.5} ${-R - 2} ${hy + 4} Z`;
  const hairBack = hs === "long"
    ? <path d={`M ${-R - 4} ${hy} Q ${-R - 12} ${hy + R * 1.6} ${-d.sw - 4} ${shY + 70} Q 0 ${shY + 82} ${d.sw + 4} ${shY + 70} Q ${R + 12} ${hy + R * 1.6} ${R + 4} ${hy} Q 0 ${hy - R - 12} ${-R - 4} ${hy} Z`} fill={`url(#${id}hair)`} />
    : hs === "elder" ? (
      <g>{[-1, 1].map((s2) => (<g key={s2}>
        <ellipse cx={s2 * R * 0.93} cy={hy + R * 0.12} rx={R * 0.24} ry={R * 0.46} fill={`url(#${id}hair)`} />
        <ellipse cx={s2 * R * 0.78} cy={hy - R * 0.3} rx={R * 0.2} ry={R * 0.28} fill={`url(#${id}hair)`} />
      </g>))}</g>)
    : hs === "bun" ? <circle cx={0} cy={hy - R - 12} r={R * 0.42} fill={`url(#${id}hair)`} />
    : hs === "pigtails" ? (
      <g>{[-1, 1].map((s) => (<g key={s}>
        <path d={`M ${s * R * 0.9} ${hy - R * 0.3} Q ${s * (R + 26)} ${hy} ${s * (R + 20)} ${hy + R * 1.25} Q ${s * (R + 6)} ${hy + R * 1.05} ${s * (R * 0.85)} ${hy + R * 0.2} Z`} fill={`url(#${id}hair)`} />
        <ellipse cx={s * (R * 0.98)} cy={hy - R * 0.18} rx={5} ry={7} fill="#FFD166" stroke="#C8962E" strokeWidth={1.5} />
      </g>))}</g>) : null;

  return (
    <g transform={`translate(${p.x ?? 0} ${(p.y ?? 0) + bob * (p.scale ?? 1)}) scale(${(p.flip ? -1 : 1) * (p.scale ?? 1)} ${p.scale ?? 1})`} opacity={p.opacity ?? 1}>
      <defs>
        <linearGradient id={`${id}skin`} x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor={shade(skin, 0.18)} /><stop offset="1" stopColor={shade(skin, -0.12)} /></linearGradient>
        <linearGradient id={`${id}shirt`} x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor={shade(shirt, 0.25)} /><stop offset="1" stopColor={shade(shirt, -0.18)} /></linearGradient>
        <linearGradient id={`${id}hair`} x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor={shade(hair, 0.25)} /><stop offset="1" stopColor={shade(hair, -0.2)} /></linearGradient>
        <radialGradient id={`${id}shadow`}><stop offset="0" stopColor="#000" stopOpacity={0.35} /><stop offset="1" stopColor="#000" stopOpacity={0} /></radialGradient>
      </defs>
      <ellipse cx={0} cy={4} rx={d.sw * 1.5} ry={9} fill={`url(#${id}shadow)`} />
      {hairBack}
      {leg(-1)}{leg(1)}
      <g transform={`translate(0 ${hipY}) scale(${breathe} ${breathe}) translate(0 ${-hipY})`}>
        {torso}
        <rect x={-R * 0.26} y={shY - neckH - 2} width={R * 0.52} height={neckH + 8} rx={5} fill={shade(skin, -0.08)} />
        <path d={`M ${-R * 0.34} ${shY - 1} Q 0 ${shY + 14} ${R * 0.34} ${shY - 1} Z`} fill={`url(#${id}skin)`} />
        {armEls}{stickEl}
      </g>
      <circle cx={-R} cy={hy + R * 0.12} r={R * 0.2} fill={shade(skin, -0.05)} />
      <circle cx={R} cy={hy + R * 0.12} r={R * 0.2} fill={shade(skin, -0.05)} />
      <ellipse cx={0} cy={hy} rx={R} ry={R * 1.04} fill={`url(#${id}skin)`} />
      {kid || kind === "woman" ? (<g opacity={0.3}><circle cx={-R * 0.62} cy={hy + R * 0.42} r={R * 0.17} fill="#FF6B81" /><circle cx={R * 0.62} cy={hy + R * 0.42} r={R * 0.17} fill="#FF6B81" /></g>) : null}
      {[-1, 1].map((s) => (
        <g key={s}>
          <g transform={`translate(${s * ex} ${ey}) scale(1 ${blink})`}>
            <ellipse cx={0} cy={0} rx={R * 0.2} ry={R * 0.25} fill="#fff" stroke={shade(skin, -0.45)} strokeWidth={1.4} />
            <circle cx={look} cy={1} r={R * 0.115} fill="#2A1A12" />
            <circle cx={look + 2} cy={-2} r={R * 0.04} fill="#fff" />
          </g>
          <path d={`M ${s * ex - R * 0.2} ${ey - R * 0.38 - (kind === "man" ? 2 : 0)} Q ${s * ex} ${ey - R * 0.5} ${s * ex + R * 0.2} ${ey - R * 0.36}`} fill="none" stroke={shade(hair, 0)} strokeWidth={kind === "man" ? 4.2 : 3} strokeLinecap="round" />
        </g>
      ))}
      <path d={`M -2 ${ey + R * 0.14} Q ${R * 0.09} ${ey + R * 0.3} -${R * 0.02} ${ey + R * 0.34}`} fill="none" stroke={shade(skin, -0.3)} strokeWidth={2.4} strokeLinecap="round" />
      {mouthEl}
      {hs !== "elder" ? <path d={cap} fill={`url(#${id}hair)`} /> : (
        <g opacity={0.9}>{[-0.5, -0.15, 0.2, 0.55].map((o, i) => (
          <path key={i} d={`M ${o * R} ${hy - R * 0.98} Q ${o * R + 5} ${hy - R * 1.2} ${o * R + 12} ${hy - R * 1.1}`} fill="none" stroke={shade(hair, -0.05)} strokeWidth={2} strokeLinecap="round" />))}</g>)}
      {elder ? (<g opacity={0.28} fill="none" stroke={shade(skin, -0.5)} strokeWidth={1.6} strokeLinecap="round">
        <path d={`M ${-R * 0.4} ${hy - R * 0.55} Q 0 ${hy - R * 0.62} ${R * 0.4} ${hy - R * 0.55}`} />
        <path d={`M ${-R * 0.32} ${hy - R * 0.42} Q 0 ${hy - R * 0.48} ${R * 0.32} ${hy - R * 0.42}`} />
        <path d={`M ${-R * 0.62} ${hy + R * 0.42} Q ${-R * 0.7} ${hy + R * 0.5} ${-R * 0.6} ${hy + R * 0.6}`} />
        <path d={`M ${R * 0.62} ${hy + R * 0.42} Q ${R * 0.7} ${hy + R * 0.5} ${R * 0.6} ${hy + R * 0.6}`} /></g>) : null}
      {moustache ? [-1, 1].map((s2) => (
        <path key={s2} d={`M 0 ${ey + R * 0.4} Q ${s2 * R * 0.2} ${ey + R * 0.3} ${s2 * R * 0.42} ${ey + R * 0.44} Q ${s2 * R * 0.2} ${ey + R * 0.52} 0 ${ey + R * 0.46} Z`}
              fill={`url(#${id}hair)`} stroke={shade(hair, -0.3)} strokeWidth={0.8} />)) : null}
      {glasses ? (<g fill="none" stroke="#3B2A1A" strokeWidth={2.6}>
        <circle cx={-ex} cy={ey} r={R * 0.29} fill="#BFE8FF" fillOpacity={0.18} /><circle cx={ex} cy={ey} r={R * 0.29} fill="#BFE8FF" fillOpacity={0.18} />
        <path d={`M ${-ex + R * 0.29} ${ey - 2} Q 0 ${ey - 8} ${ex - R * 0.29} ${ey - 2}`} />
        <path d={`M ${-ex - R * 0.29} ${ey} L ${-R * 0.98} ${ey - 2}`} /><path d={`M ${ex + R * 0.29} ${ey} L ${R * 0.98} ${ey - 2}`} />
        <path d={`M ${-ex - R * 0.16} ${ey - R * 0.16} L ${-ex - R * 0.02} ${ey - R * 0.24}`} stroke="#fff" strokeWidth={2} opacity={0.8} /></g>) : null}
      {hs === "short" && kind === "boy" ? <path d={`M ${-R * 0.5} ${hy - R * 0.78} Q ${-R * 0.1} ${hy - R * 1.28} ${R * 0.55} ${hy - R * 0.84} Q ${R * 0.1} ${hy - R * 0.9} ${-R * 0.5} ${hy - R * 0.78} Z`} fill={`url(#${id}hair)`} /> : null}
      {hs === "long" || hs === "pigtails" ? <path d={`M ${-R * 0.95} ${hy - R * 0.05} Q ${-R * 0.55} ${hy - R * 0.95} ${R * 0.15} ${hy - R * 0.72} Q ${R * 0.8} ${hy - R * 0.62} ${R * 0.95} ${hy - R * 0.05} Q ${R * 0.5} ${hy - R * 0.55} ${-R * 0.1} ${hy - R * 0.5} Q ${-R * 0.6} ${hy - R * 0.4} ${-R * 0.95} ${hy - R * 0.05} Z`} fill={`url(#${id}hair)`} /> : null}
    </g>
  );
};
