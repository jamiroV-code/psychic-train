import type { DirectionLane, DirectionLaneResult } from "@/lib/types/direction";

const CENTER = 300;
const RADII = [275, 267, 242, 198, 148, 100];
const RINGS = RADII.map(radius => Array.from({ length: 181 }, (_, i) => {
  const angle = i * Math.PI / 90;
  const r = radius + 0.45 * Math.sin(angle * 5 + radius);
  return `${i ? "L" : "M"}${(CENTER + Math.cos(angle) * r).toFixed(2)},${(CENTER + Math.sin(angle) * r).toFixed(2)}`;
}).join(" ") + " Z");
const TICKS = Array.from({ length: 72 }, (_, i) => {
  const a = i * Math.PI / 36, inner = i % 3 ? 255 : 246;
  return `M${(CENTER + Math.cos(a) * inner).toFixed(2)},${(CENTER + Math.sin(a) * inner).toFixed(2)} L${(CENTER + Math.cos(a) * 265).toFixed(2)},${(CENTER + Math.sin(a) * 265).toFixed(2)}`;
}).join(" ");
const TRACKS: Record<DirectionLane, number> = { cycle: 242, htf: 198, mtf: 148, ltf: 100 };
const ANGLES = { "-1": -135, "0": -90, "1": -45 };

export function DirectionDial({ lanes, selected }: { lanes: Record<DirectionLane, DirectionLaneResult> | null; selected: DirectionLane | "perp" }) {
  return <div className="direction-dial">
    <svg viewBox="0 0 600 600" aria-hidden="true" focusable="false" className="direction-dial__drawing">
      <g fill="none" stroke="currentColor" strokeWidth="1" strokeLinecap="round" strokeLinejoin="round">
        {RINGS.map((d, i) => <path key={i} d={d} strokeWidth={i === 0 ? 2 : 1} />)}
        <path d={TICKS} />
        <path className="direction-dial__etching" d="M90 430 Q145 375 220 423 M94 435 Q150 383 216 429 M380 423 Q455 375 510 430 M384 429 Q450 383 506 435 M125 404 L119 389 M150 398 L148 378 M177 402 L181 382 M475 404 L481 389 M450 398 L452 378 M423 402 L419 382" />
        {([-135, -90, -45] as const).flatMap(angle => [198, 148, 100].map(radius => {
          const radians = angle * Math.PI / 180;
          return <circle key={`${angle}-${radius}`} cx={(CENTER + Math.cos(radians) * radius).toFixed(2)} cy={(CENTER + Math.sin(radians) * radius).toFixed(2)} r="3" />;
        }))}
      </g>
      {(["cycle", "htf", "mtf", "ltf"] as const).map(lane => {
        const reading = lanes?.[lane].reading;
        if (reading === null || reading === undefined) return null;
        const angle = ANGLES[String(reading) as keyof typeof ANGLES];
        const radius = TRACKS[lane];
        return <g key={lane} className={`direction-dial__hand direction-dial__hand--${lane}`} data-lane={lane} data-reading={reading}
          style={{ transform: `rotate(${angle + 90}deg)`, transformOrigin: "300px 300px" }}>
          {lane === "cycle" ? <path d="M300 58 L315 104 L306 98 L304 325 Q300 333 296 325 L294 98 L285 104 Z" fill="currentColor" stroke="currentColor" strokeWidth={selected === lane ? 3 : 1} />
            : <><path d={`M300 300 L300 ${CENTER - radius}`} fill="none" stroke="currentColor" strokeWidth={selected === lane ? 3 : 1.5} strokeDasharray={lane === "mtf" ? "5 4" : lane === "ltf" ? "2 4" : undefined} />
              {lane === "htf" ? <path d={`M300 ${CENTER - radius - 13} l13 23 h-26 Z`} className="direction-dial__marker" strokeWidth={selected === lane ? 3 : 2} />
                : lane === "mtf" ? <rect x="290" y={CENTER - radius - 10} width="20" height="20" className="direction-dial__marker" strokeWidth={selected === lane ? 3 : 2} />
                  : <circle cx="300" cy={CENTER - radius} r="10" className="direction-dial__marker" strokeWidth={selected === lane ? 3 : 2} />}</>}
        </g>;
      })}
      <circle cx="300" cy="300" r="12" className="direction-dial__marker" strokeWidth="2" />
      <circle cx="300" cy="300" r="4" fill="currentColor" />
      <path d="M216 462 H384 M229 469 H371 M262 487 H338" fill="none" stroke="currentColor" strokeWidth="1" />
    </svg>
    <div className="direction-dial__seal"><span>justowling</span><small>context · horizons · trigger</small></div>
    <div className="direction-dial__key" aria-label="Categorical instrument positions"><span>Bearish</span><span>Neutral</span><span>Bullish</span></div>
    <p className="direction-dial__caption">Cycle — broad arrow · HTF △ · MTF □ · LTF ○<br />No hand means no current reading, not neutral.</p>
  </div>;
}
