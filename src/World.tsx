// World.tsx - scrolling cartoon village for 1280x720 Remotion scenes (parallax layers, seamless tiling).
//   <VillageWorld frame={frame} scroll={distanceWalkedInPx} />       // everything at once, then draw your <Person> on top
// Or use the layers one by one: <Sky/> <Hills/> <Village/> <Trees/> <Road/> <Birds/> <BanyanTree/>.
// `scroll` = how far the walker has travelled (px). Set it to 0 when the character stops: the world stops with him.
// Character feet belong at about y = 650 (on the road). Only imports React.
import React from "react";

const W = 1280;
const mod = (a: number, n: number) => ((a % n) + n) % n;
/** draws `children` twice side by side and slides them left by `scroll` (seamless loop every 1280px) */
const Tile: React.FC<{ scroll: number; children: React.ReactNode }> = ({ scroll, children }) => {
  const x0 = -mod(scroll, W);
  return (<g><g transform={`translate(${x0} 0)`}>{children}</g><g transform={`translate(${x0 + W} 0)`}>{children}</g></g>);
};

export const Sky: React.FC<{ frame?: number }> = ({ frame = 0 }) => {
  const cloud = (x: number, y: number, s: number, k: number) => (
    <g key={k} transform={`translate(${mod(x - frame * (0.35 + 0.1 * k), W + 400) - 200} ${y + 4 * Math.sin(frame * 0.03 + k)}) scale(${s})`} opacity={0.95}>
      <ellipse cx={0} cy={0} rx={70} ry={26} fill="url(#wCloud)" /><ellipse cx={-42} cy={8} rx={44} ry={20} fill="url(#wCloud)" />
      <ellipse cx={46} cy={8} rx={50} ry={21} fill="url(#wCloud)" /><ellipse cx={8} cy={-18} rx={40} ry={24} fill="url(#wCloud)" />
    </g>);
  return (
    <g>
      <defs>
        <linearGradient id="wSky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#4FB3F6" /><stop offset="0.6" stopColor="#A8E0FF" /><stop offset="1" stopColor="#FFF3C9" /></linearGradient>
        <radialGradient id="wSun"><stop offset="0" stopColor="#FFFBE0" /><stop offset="0.35" stopColor="#FFE680" /><stop offset="1" stopColor="#FFE680" stopOpacity={0} /></radialGradient>
        <linearGradient id="wCloud" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#FFFFFF" /><stop offset="1" stopColor="#DCEBFA" /></linearGradient>
      </defs>
      <rect width={W} height={500} fill="url(#wSky)" />
      <circle cx={1040} cy={130} r={150 + 8 * Math.sin(frame * 0.05)} fill="url(#wSun)" />
      <circle cx={1040} cy={130} r={46} fill="#FFF1A8" />
      {[cloud(150, 110, 1.1, 0), cloud(600, 70, 0.8, 1), cloud(950, 190, 1.0, 2), cloud(1250, 120, 0.7, 3)]}
    </g>
  );
};

const hillPath = (base: number, a1: number, a2: number, ph: number) => {
  let d = `M 0 720 L 0 ${base}`;
  for (let x = 0; x <= W; x += 20) {
    const y = base - a1 * Math.sin((2 * Math.PI * x) / W + ph) - a2 * Math.sin((6 * Math.PI * x) / W + ph * 2);
    d += ` L ${x} ${y.toFixed(1)}`;
  }
  return d + ` L ${W} 720 Z`;
};

export const Hills: React.FC<{ scroll?: number }> = ({ scroll = 0 }) => (
  <g>
    <defs>
      <linearGradient id="wHill1" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#9BC9C2" /><stop offset="1" stopColor="#CFE8D0" /></linearGradient>
      <linearGradient id="wHill2" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#6DB98A" /><stop offset="1" stopColor="#A5D6A0" /></linearGradient>
    </defs>
    <Tile scroll={scroll * 0.18}><path d={hillPath(430, 46, 14, 0.5)} fill="url(#wHill1)" /></Tile>
    <Tile scroll={scroll * 0.35}><path d={hillPath(480, 34, 12, 2.1)} fill="url(#wHill2)" /></Tile>
  </g>
);

const Hut: React.FC<{ x: number; y: number; s?: number; wall?: string; roof?: string }> = ({ x, y, s = 1, wall = "#F2D3A0", roof = "#B9772F" }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <rect x={-60} y={-80} width={120} height={80} fill={wall} stroke="#9C7A4B" strokeWidth={2.5} />
    <rect x={-60} y={-24} width={120} height={24} fill="#000" opacity={0.08} />
    <path d="M -82 -76 L 0 -142 L 82 -76 Z" fill={roof} stroke="#6E4616" strokeWidth={3} strokeLinejoin="round" />
    {[-52, -34, -16, 2, 20, 38, 56].map((o) => <path key={o} d={`M ${o * 0.5} -138 L ${o} -80`} stroke="#6E4616" strokeWidth={1.6} opacity={0.55} />)}
    <rect x={-14} y={-52} width={28} height={52} rx={4} fill="#7A4B2A" stroke="#4E2E17" strokeWidth={2} /><circle cx={7} cy={-26} r={2.2} fill="#F2C46B" />
    <rect x={-52} y={-62} width={26} height={24} rx={3} fill="#BFE8FF" stroke="#4E2E17" strokeWidth={2} /><path d="M -39 -62 V -38 M -52 -50 H -26" stroke="#4E2E17" strokeWidth={1.6} />
    <rect x={28} y={-62} width={26} height={24} rx={3} fill="#BFE8FF" stroke="#4E2E17" strokeWidth={2} /><path d="M 41 -62 V -38 M 28 -50 H 54" stroke="#4E2E17" strokeWidth={1.6} />
  </g>
);

const Tree: React.FC<{ x: number; y: number; s?: number; hue?: number }> = ({ x, y, s = 1, hue = 0 }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M -9 0 Q -7 -50 -5 -86 L 5 -86 Q 8 -50 10 0 Z" fill="url(#wTrunk)" stroke="#4E2E17" strokeWidth={2} />
    <circle cx={-34} cy={-104} r={38} fill="url(#wLeaf)" style={{ filter: `hue-rotate(${hue}deg)` }} />
    <circle cx={34} cy={-108} r={40} fill="url(#wLeaf)" style={{ filter: `hue-rotate(${hue}deg)` }} />
    <circle cx={0} cy={-136} r={46} fill="url(#wLeaf)" style={{ filter: `hue-rotate(${hue}deg)` }} />
    <circle cx={-10} cy={-100} r={34} fill="url(#wLeaf)" style={{ filter: `hue-rotate(${hue}deg)` }} />
    <ellipse cx={-14} cy={-150} rx={16} ry={9} fill="#fff" opacity={0.18} />
  </g>
);

const TreeDefs = () => (
  <defs>
    <linearGradient id="wTrunk" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#8A5A2B" /><stop offset="0.5" stopColor="#B07A42" /><stop offset="1" stopColor="#6B4220" /></linearGradient>
    <radialGradient id="wLeaf" cx="35%" cy="30%" r="80%"><stop offset="0" stopColor="#8FD66B" /><stop offset="0.6" stopColor="#3F9E4B" /><stop offset="1" stopColor="#23703A" /></radialGradient>
  </defs>
);

/** mid-distance village: huts and trees, scrolls at 0.6x */
export const Village: React.FC<{ scroll?: number }> = ({ scroll = 0 }) => (
  <g>
    <TreeDefs />
    <rect y={470} width={W} height={250} fill="url(#wGrass)" />
    <defs><linearGradient id="wGrass" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#8ED081" /><stop offset="1" stopColor="#5DAA5A" /></linearGradient></defs>
    <Tile scroll={scroll * 0.6}>
      <Hut x={170} y={560} s={0.8} /><Tree x={330} y={556} s={0.7} /><Hut x={560} y={565} s={0.9} wall="#F6E0B5" roof="#A5652A" />
      <Tree x={760} y={558} s={0.75} hue={15} /><Hut x={950} y={560} s={0.85} wall="#EBC891" /><Tree x={1130} y={556} s={0.65} />
    </Tile>
  </g>
);

/** foreground trees, lamp posts, milestones along the road edge, scrolls at 1.0x */
export const Trees: React.FC<{ scroll?: number }> = ({ scroll = 0 }) => (
  <Tile scroll={scroll * 1.0}>
    <Tree x={120} y={600} s={1.15} /><Tree x={640} y={604} s={1.3} hue={-12} />
    <g transform="translate(400 606)"><rect x={-14} y={-46} width={28} height={46} rx={7} fill="#E5E1D6" stroke="#8D877A" strokeWidth={2.5} /><text x={0} y={-20} textAnchor="middle" fontSize={13} fontWeight={700} fill="#5A5548" fontFamily="sans-serif">5 km</text></g>
    <g transform="translate(900 606)"><rect x={-4} y={-120} width={8} height={120} fill="#4E4A44" /><rect x={-20} y={-132} width={40} height={14} rx={6} fill="#4E4A44" /><ellipse cx={0} cy={-114} rx={14} ry={5} fill="#FFE680" opacity={0.9} /></g>
    <Tree x={1090} y={602} s={1.0} hue={20} />
  </Tile>
);

/** dirt road in the foreground with scrolling dashes + pebbles, scrolls at 1.0x (match the walker's stride) */
export const Road: React.FC<{ scroll?: number }> = ({ scroll = 0 }) => (
  <g>
    <defs><linearGradient id="wRoad" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#D9B98A" /><stop offset="1" stopColor="#B88E5C" /></linearGradient></defs>
    <path d="M 0 610 L 1280 610 L 1280 720 L 0 720 Z" fill="url(#wRoad)" />
    <rect y={610} width={W} height={6} fill="#8FBF6A" />
    <Tile scroll={scroll * 1.0}>
      {[0, 1, 2, 3, 4].map((i) => <rect key={i} x={i * 260 + 40} y={676} width={110} height={10} rx={5} fill="#FFF3D1" opacity={0.7} />)}
      {[70, 210, 390, 520, 700, 840, 1010, 1160].map((x, i) => <ellipse key={i} cx={x} cy={640 + (i % 3) * 22} rx={7 + (i % 2) * 3} ry={4} fill="#8F6B3E" opacity={0.5} />)}
    </Tile>
  </g>
);

export const Birds: React.FC<{ frame?: number; y?: number }> = ({ frame = 0, y = 150 }) => (
  <g>{[0, 1, 2].map((i) => {
    const x = mod(frame * (2.2 + i * 0.4) - 100 - i * 140, W + 300) - 100, yy = y + i * 34 + 10 * Math.sin(frame * 0.12 + i);
    const flap = Math.sin(frame * 0.4 + i) * 9;
    return <path key={i} d={`M ${x - 16} ${yy + flap} Q ${x - 8} ${yy - 8} ${x} ${yy} Q ${x + 8} ${yy - 8} ${x + 16} ${yy + flap}`} fill="none" stroke="#3B3B4F" strokeWidth={3} strokeLinecap="round" />;
  })}</g>
);

/** huge banyan tree with hanging roots and a pool of shade; (x,y) = base of the trunk on the ground. ~460px wide at scale 1 */
export const BanyanTree: React.FC<{ x: number; y: number; scale?: number; frame?: number }> = ({ x, y, scale = 1, frame = 0 }) => (
  <g transform={`translate(${x} ${y}) scale(${scale})`}>
    <defs>
      <radialGradient id="wBan" cx="40%" cy="30%" r="80%"><stop offset="0" stopColor="#7BCB63" /><stop offset="0.6" stopColor="#2F8A47" /><stop offset="1" stopColor="#1B5E33" /></radialGradient>
      <radialGradient id="wShade"><stop offset="0" stopColor="#1B3B1F" stopOpacity={0.45} /><stop offset="1" stopColor="#1B3B1F" stopOpacity={0} /></radialGradient>
    </defs>
    <ellipse cx={0} cy={6} rx={270} ry={26} fill="url(#wShade)" />
    <path d="M -34 0 Q -26 -90 -18 -170 L 24 -170 Q 34 -90 44 0 Z" fill="url(#wTrunk)" stroke="#4E2E17" strokeWidth={3} />
    {[-150, -105, -60, 70, 120, 170].map((rx, i) => <path key={i} d={`M ${rx} -170 Q ${rx + 6 * Math.sin(frame * 0.05 + i)} -80 ${rx * 0.9} 0`} fill="none" stroke="#7A4F26" strokeWidth={6} strokeLinecap="round" />)}
    {[[-150, -215, 82], [-60, -250, 96], [50, -255, 100], [150, -220, 84], [-20, -200, 90], [-110, -175, 64], [120, -175, 66]].map(([cx, cy, r], i) =>
      <circle key={i} cx={cx} cy={cy + 3 * Math.sin(frame * 0.04 + i)} r={r} fill="url(#wBan)" />)}
    <ellipse cx={-60} cy={-290} rx={46} ry={16} fill="#fff" opacity={0.15} />
  </g>
);

/** everything at once. scroll = distance walked (px); layers move at different speeds for depth. */
export const VillageWorld: React.FC<{ frame?: number; scroll?: number; birds?: boolean }> = ({ frame = 0, scroll = 0, birds = true }) => (
  <g>
    <Sky frame={frame} />
    {birds ? <Birds frame={frame} /> : null}
    <Hills scroll={scroll} />
    <Village scroll={scroll} />
    <Trees scroll={scroll} />
    <Road scroll={scroll} />
  </g>
);
