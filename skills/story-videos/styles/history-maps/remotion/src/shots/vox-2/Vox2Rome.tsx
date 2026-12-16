import React from 'react';
import { AbsoluteFill, Sequence, interpolate, useCurrentFrame } from 'remotion';
import { CollageBoard, EASE_INOUT, Grain, LabelChip, Layer, PaperBG, SerifStatement, VOX } from '../../lib/collage';
import { GeoLayer, Ring, makeMapScale, ringsAt, ringsPath } from '../../lib/map';
import { LAND_MED } from '../../lib/geo/land-med';
import { ROME_60BC } from '../../lib/geo/rome-60bc';
import { ROME_117AD } from '../../lib/geo/rome-117ad';
import { VO } from './vo.gen';

// =============================================================================
// COMPOSITION CONFIG — "How Rome Took the Mediterranean", the history-map vox short.
// The map is REAL data, not an AI picture: Natural Earth land (public domain) and the Ancient
// World Mapping Center's Roman extents for 60 BC and AD 117 (ODbL), via tools/geo_layer.py.
// Beats + VO contract: vox-shorts/vox-2-rome/beats.json.
// =============================================================================
export const compositionConfig = {
  id: 'Vox2Rome',
  durationInSeconds: 38,
  fps: 30,
  width: 1080,
  height: 1920,
};

const W = 1080;
const H = 1920;
const FPS = 30;
const clamp = { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' } as const;

// CUES come straight from the real ElevenLabs word times: cue(line, word) = global frame.
const cue = (line: number, word: string): number => {
  const w = VO[line].words?.find((x) => x.w.toLowerCase().startsWith(word.toLowerCase()));
  if (!w) throw new Error(`no word "${word}" in VO line ${line}`);
  return Math.round(w.start * FPS);
};
const CUE = {
  rome: cue(0, 'Rome'),
  carthage: cue(1, 'Carthage'),
  sicily: cue(1, 'Sicily'),
  spain: cue(1, 'Spain'),
  greece: cue(2, 'Greece'),
  asia: cue(2, 'Asia'),
  sixty: cue(2, 'sixty'),
  med: cue(2, 'Mediterranean'),
  caesar: cue(3, 'Caesar'),
  gaul: cue(3, 'Gaul'),
  egypt: cue(3, 'Egypt'),
  britain: cue(3, 'Britain'),
  ad117: cue(4, 'seventeen'),
  size: cue(4, 'size'),
  mare: cue(5, 'Mare'),
  our: cue(5, 'Our'),
};

// Map card: real Mercator over lon -10.5..42, lat 27..57 (lib/map.tsx), 1000 px wide.
const MAP_W = 1000;
const SCALE = makeMapScale([-10.5, 42], [27, 57], { x: 0, y: 0, w: MAP_W });
const MAP_H = SCALE.box.h;
const MAP = { cx: 540, cy: 1010 };
const mapPt = (lon: number, lat: number) => {
  const [x, y] = SCALE.px(lon, lat);
  return { x: MAP.cx - MAP_W / 2 + x, y: MAP.cy - MAP_H / 2 + y };
};

const ROME: [number, number] = [12.5, 41.9];
// Rome c. 264 BC: the Italian mainland of the 60 BC extent, cut south of the Arno–Rubicon
// line (Pisa to Ariminum). An APPROXIMATION drawn from that line, not a surveyed border.
const ITALY = ringsAt(ROME_60BC, ROME[0], ROME[1]);
const SOUTH_OF_ARNO_RUBICON: Ring = [[5, 43.9], [10.25, 43.72], [12.55, 44.06], [20, 44.06], [20, 36], [5, 36], [5, 43.9]];

const SEA = '#a3c1b8';
const LAND = '#f1e7d0';
const ROME_264 = '#7e2219';
const ROME_60 = VOX.red;
const ROME_117 = '#de6b55';

// Reveal progress for a territory spreading from Rome between two frames.
const useGrow = (a: number, b: number) => interpolate(useCurrentFrame(), [a, b], [0, 1], { easing: EASE_INOUT, ...clamp });

const RomanMap: React.FC = () => {
  const t264 = useGrow(CUE.rome - 4, CUE.rome + 26);
  const t60 = useGrow(CUE.sicily - 20, CUE.med + 10);
  const t117 = useGrow(CUE.caesar, CUE.britain + 40);
  return (
    <div style={{ width: MAP_W, height: MAP_H, background: SEA, boxShadow: '0 14px 34px rgba(40,28,12,0.35)', outline: `10px solid ${VOX.cream}` }}>
      <svg width={MAP_W} height={MAP_H} viewBox={`0 0 ${MAP_W} ${MAP_H}`} style={{ display: 'block' }}>
        <path d={ringsPath(SCALE, LAND_MED)} fill={LAND} fillRule="evenodd" />
        {/* newest extent underneath, so older ones stay visible as darker rings of growth */}
        <GeoLayer scale={SCALE} rings={ROME_117AD} fill={ROME_117} stroke={ROME_117} strokeWidth={1.6} grow={{ from: ROME, t: t117 }} />
        <GeoLayer scale={SCALE} rings={ROME_60BC} fill={ROME_60} stroke={ROME_60} strokeWidth={1.6} grow={{ from: ROME, t: t60 }} />
        <GeoLayer scale={SCALE} rings={ITALY} fill={ROME_264} stroke={ROME_264} strokeWidth={1} within={SOUTH_OF_ARNO_RUBICON} grow={{ from: ROME, t: t264 }} />
        <path d={ringsPath(SCALE, LAND_MED)} fill="none" stroke={VOX.ink} strokeWidth={1.6} strokeLinejoin="round" opacity={0.85} />
      </svg>
    </div>
  );
};

// Fades a group out over its last `dur` local frames.
const Fade: React.FC<{ out: number; dur?: number; children: React.ReactNode }> = ({ out, dur = 14, children }) => {
  const frame = useCurrentFrame();
  return <div style={{ opacity: interpolate(frame, [out - dur, out], [1, 0], clamp) }}>{children}</div>;
};

const ITA = mapPt(12.8, 42.6);
const MID = mapPt(13, 39);
const CAM = [
  { f: 0, x: 540, y: 960, z: 1 },
  { f: CUE.rome - 10, x: 540, y: 960, z: 1 },
  { f: CUE.rome + 35, x: ITA.x, y: ITA.y, z: 1.9 },
  { f: CUE.carthage + 10, x: ITA.x, y: ITA.y + 20, z: 1.95 },
  { f: CUE.sicily, x: MID.x, y: MID.y, z: 1.2 },
  { f: CUE.caesar - 10, x: MID.x - 10, y: MID.y - 10, z: 1.14 },
  { f: CUE.caesar + 30, x: 540, y: 1000, z: 1.02 },
  { f: CUE.mare - 20, x: 540, y: 1000, z: 1.02 },
  { f: 38 * FPS, x: 540, y: 980, z: 1.06 },
];

// Place chips: [label, kicker, lon, lat, cue]
type Pin = [string, string, number, number, number, number?];
const PINS_A: Pin[] = [
  ['Rome', 'Capital', 12.5, 41.9, CUE.rome, -40],
  ['Carthage', 'Rival', 10.2, 36.8, CUE.carthage, 52],
  ['Sicily', '241 BC', 14.6, 37.5, CUE.sicily, -10],
  ['Spain', 'from 206 BC', -4, 39.5, CUE.spain, 0],
  ['Greece', '146 BC', 22.3, 38.9, CUE.greece, 44],
  ['Asia Minor', '133 BC', 31, 39.2, CUE.asia, -36],
];
const PINS_B: Pin[] = [
  ['Gaul', '50 BC', 2.5, 46.6, CUE.gaul, 0],
  ['Egypt', '30 BC', 30.5, 29.2, CUE.egypt, 0],
  ['Britain', 'AD 43', -1.5, 52.4, CUE.britain, 0],
];

const Pins: React.FC<{ pins: Pin[]; from: number; size: number }> = ({ pins, from, size }) => (
  <>
    {pins.map(([text, kicker, lon, lat, at, dy = 0], i) => {
      const p = mapPt(lon, lat);
      return (
        <LabelChip key={text} x={p.x} y={p.y + dy} at={at - from} text={text} kicker={kicker} accent={VOX.ink} kickerColor={VOX.red} size={size} rotate={i % 2 ? 1.4 : -1.6} depth={0.02} />
      );
    })}
  </>
);

const YEARS: [string, number, number][] = [
  ['264 BC', -10, CUE.sixty],
  ['60 BC', CUE.sixty, CUE.ad117],
  ['AD 117', CUE.ad117, 38 * FPS + 1],
];

const Vox2Rome: React.FC = () => (
  <AbsoluteFill style={{ backgroundColor: VOX.paper }}>
    <CollageBoard cam={CAM}>
      <PaperBG w={W} h={H} />

      <SerifStatement x={540} y={360} w={980} at={-45} size={80} words={[{ t: 'How' }, { t: 'Rome', hl: true }, { t: 'took' }, { t: 'the' }, { t: 'Mediterranean' }]} />

      <Layer x={MAP.cx} y={MAP.cy} w={MAP_W} at={0} enter="none" drift={0.25}>
        <RomanMap />
      </Layer>

      <Sequence from={0} durationInFrames={CUE.caesar} layout="none">
        <Fade out={CUE.caesar}>
          <Pins pins={PINS_A} from={0} size={26} />
        </Fade>
      </Sequence>
      <Sequence from={CUE.caesar} durationInFrames={CUE.ad117 - CUE.caesar + 10} layout="none">
        <Fade out={CUE.ad117 - CUE.caesar + 10}>
          <Pins pins={PINS_B} from={CUE.caesar} size={28} />
        </Fade>
      </Sequence>

      <Sequence from={CUE.mare} layout="none">
        <SerifStatement x={mapPt(17, 35.2).x} y={mapPt(17, 35.2).y} w={720} at={0} size={64} backing words={[{ t: 'Mare' }, { t: 'Nostrum.', hl: true }]} />
        <Sequence from={CUE.our - CUE.mare} layout="none">
          <LabelChip x={mapPt(17, 35.2).x} y={mapPt(17, 35.2).y + 95} at={0} text="“Our sea”" size={34} rotate={1.2} />
        </Sequence>
      </Sequence>
    </CollageBoard>
    {/* the year sits outside the board: a fixed caption the camera never crops */}
    {YEARS.map(([text, a, b]) => (
      <Sequence key={text} from={Math.max(0, a)} durationInFrames={b - Math.max(0, a)} layout="none">
        <Fade out={b - Math.max(0, a)} dur={6}>
          <LabelChip x={540} y={1585} at={a < 0 ? a : 0} text={text} kicker="The Roman world" accent={VOX.red} size={58} rotate={-1.2} />
        </Fade>
      </Sequence>
    ))}
    <Grain opacity={0.055} />
  </AbsoluteFill>
);

export default Vox2Rome;
