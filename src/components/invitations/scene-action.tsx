import type { CSSProperties, ReactNode } from "react";
import type { Cue, Direction } from "@/lib/invitations/scene-direction";
import s from "./scene-action.module.css";

// All artwork uses a 100 × 200 drawing plane. Timings are fractions of the
// existing reveal clock, so replay, preview and custom speeds stay in sync.
type Pose = readonly [x: number, y: number, rotation?: number, size?: number];
function pose([x, y, angle = 0, k = 1]: Pose) {
  return `translate(${x}px,${y}px) rotate(${angle}deg) scale(${k})`;
}
function time(start: number, span: number) {
  return { "--start": start, "--span": span } as CSSProperties;
}
function fly(
  child: ReactNode,
  from: Pose,
  pass: Pose,
  to: Pose,
  start = 0.25,
  span = 0.4,
  linear = false,
) {
  const style = {
    ...time(start, span),
    "--from": pose(from),
    "--pass": pose(pass),
    "--to": pose(to),
  } as CSSProperties;
  return (
    <g className={linear ? s.motion + " " + s.stream : s.motion} style={style}>
      {child}
    </g>
  );
}
const ivory = "#fff8d9",
  gold = "#ffcf68",
  dark = "#442d32",
  pink = "#ffac94",
  blue = "#9ff4f9",
  foil = "var(--gleam)";
function draw(
  d: string,
  color = ivory,
  start = 0.27,
  span = 0.37,
  width = 0.68,
) {
  return (
    <path
      className={s.motion + " " + s.line}
      pathLength={1}
      d={d}
      style={{ ...time(start, span), color, strokeWidth: width }}
    />
  );
}
function series(n: number, paint: (i: number) => ReactNode) {
  return Array.from({ length: n }, (_, i) => <g key={i}>{paint(i)}</g>);
}
function star(x: number, y: number, k = 1, start = 0.3) {
  return (
    <g transform={`translate(${x} ${y}) scale(${k})`}>
      <path
        className={s.motion + " " + s.flash}
        style={time(start, 0.235)}
        d="M0 -10 Q.7 -1 7 0 Q.7 .6 0 10 Q-.7 .6 -7 0 Q-.7 -1 0 -10"
        fill={ivory}
        stroke={gold}
        strokeWidth=".23"
      />
    </g>
  );
}
function ring(
  x: number,
  y: number,
  r: number,
  at = 0.28,
  color = ivory,
  ratio = 1,
) {
  return (
    <g transform={`translate(${x} ${y}) scale(1 ${ratio})`}>
      {fly(
        <circle r={r} stroke={color} strokeWidth=".65" />,
        [0, 0, 0, 0.07],
        [0, 0, 0, 0.76],
        [0, 0, 0, 1.3],
        at,
        0.3,
      )}
    </g>
  );
}
const leaf = "M0 5 Q-8 -3 3 -8 Q7 -1 0 5 M0 4 L2 -5";
const petal = "M0 4 C-3 3 -6 -3 -2 -5 Q0 -5 0 -3 Q3 -7 4 -4 Q5 1 0 4";
const wing = "M-9 -2 Q-4 -4 0 1 Q4 -4 9 -3 Q3 -1 0 3 Q-4 -1 -9 -2";
const grain = "M0 -6 Q5 1 0 3 Q-5 1 0 -6";
const plume =
  "M-4 9 Q-3 4 -6 -2 L-2 -1 L-6 -5 Q-6 -14 8 -19 Q10 -9 4 -5 L8 -7 Q7 1 -4 9 M-7 14 Q-3 5 4 -11";
const inkStroke = { stroke: dark, strokeWidth: 0.31 };
const ice = [ivory, blue, "#fff"];
const confetti = [gold, pink, blue, "#ee7756"];
const seeds = [
  -32, 13, -8, 26, -18, 5, 39, -24, 18, -2, 32, -40, 9, -14, 22, -29,
];
function falling(
  cue:
    | "leaves"
    | "petals"
    | "blossom"
    | "snow"
    | "rain"
    | "sprinkles"
    | "streamers",
) {
  const drift = cue === "snow" || cue === "blossom";
  const colors =
    cue === "leaves"
      ? ["#be5427", "#efb547", "#e78b28", foil]
      : cue === "petals" || cue === "blossom"
        ? ["#f493a3", ivory, "#ffcdc1"]
        : drift
          ? ice
          : confetti;
  return series(
    cue === "rain" || cue === "snow" ? 16 : cue === "blossom" ? 11 : 8,
    (i) => {
      const x = seeds[i],
        y = seeds[(i + 4) % 16] * 0.78,
        k = (0.5 + (i % 4) * 0.14) * (drift ? 0.7 : 1);
      const color = colors[i % colors.length],
        side = i % 2 ? 1 : -1;
      if (cue === "rain")
        return fly(
          <path d="M0 0l-3 16" stroke="#fff" strokeWidth=".54" />,
          [x + 8, y - 45],
          [x, y],
          [x - 11, y + 60],
          0.21 + i * 0.016,
          0.21,
          true,
        );
      const art =
        cue === "snow" ? (
          <circle r="1.7" fill={color} />
        ) : cue === "streamers" ? (
          <path
            d="M0 -8C14 0 -10 -4 -1 3S-4 6 0 10"
            stroke={color}
            strokeWidth="1.9"
          />
        ) : cue === "sprinkles" ? (
          <rect x="-1" y="-3" width="2.1" height="6" rx="1" fill={color} />
        ) : (
          <path
            d={cue === "leaves" ? leaf : petal}
            fill={color}
            stroke={ivory}
            strokeWidth=".29"
          />
        );
      const blast = cue === "streamers";
      return fly(
        art,
        blast ? [0, 12, 30, 0.1] : [x - 9, y - 22, x * 4, k],
        [x + side * 6, y, side * 90, k],
        [x + 12, y + (drift ? 19 : 36), side * 235, k * 0.63],
        0.21 + (i % 6) * 0.022,
        0.37,
        true,
      );
    },
  );
}
function air(cue: "dust" | "bubbles" | "pollen" | "fireflies" | "embers") {
  return series(cue === "bubbles" ? 9 : 15, (i) => {
    const x = seeds[i],
      y = seeds[(i + 5) % 16],
      k = 0.45 + (i % 5) * 0.19;
    const hot = cue === "embers",
      wide = cue === "dust" || cue === "fireflies" || cue === "pollen";
    const color = hot ? "#ff8328" : cue === "pollen" ? gold : ivory;
    const art =
      cue === "bubbles" ? (
        <>
          <circle
            r="4.3"
            stroke={ivory}
            strokeWidth=".45"
            fill={blue}
            fillOpacity=".15"
          />
          <path d="M-2.8 -1Q-2.6 -2.5 -.6 -3" stroke="#fff" strokeWidth="1" />
        </>
      ) : (
        <>
          <circle
            r={hot ? 2.1 : 2.6}
            fill={hot ? "#f53915" : gold}
            opacity=".23"
          />
          <circle r={wide ? 1.08 : 0.81} fill={color} />
        </>
      );
    return fly(
      art,
      [hot ? x * 0.31 : x, wide ? y + 7 : 12, 0, k * 0.3],
      [x * 0.77, wide ? y : -19 + y * 0.33, 0, k],
      [x + 6, wide ? y - 13 : -52, 0, k * 0.63],
      0.225 + (i % 7) * 0.028,
      0.3,
      true,
    );
  });
}
function critter(cue: "bee" | "dragonfly" | "butterfly") {
  const bee = cue === "bee",
    thin = cue === "dragonfly";
  const art = (
    <>
      {bee ? (
        <>
          <ellipse rx="4" ry="2.8" fill={gold} stroke={dark} strokeWidth=".6" />
          <path d="M-2 -2v4 M.5 -2v4" stroke={dark} strokeWidth="1.2" />
          <circle cx="3.6" cy="-.5" r="1.7" fill={dark} />
        </>
      ) : (
        <path
          d={thin ? "M-6 7L5 -5" : "M-2 5L2 -5M1 -4Q0 -7 -1 -7M1 -4Q5 -7 5 -5"}
          stroke={dark}
          strokeWidth=".9"
        />
      )}
      {[-1, 1].map((side) => (
        <g key={side} transform={`scale(${side} 1)`}>
          <path
            className={s.wing}
            d={
              bee
                ? "M0 0Q-7 -3 -5 -7Q0 -8 0 0"
                : thin
                  ? "M0 0 Q16 -14 17 -8 Q17 -4 0 0 Q16 -2 14 3 Q10 6 0 0"
                  : "M0 0C15 -18 15 -3 7 0C13 6 3 12 0 1Z"
            }
            fill={bee ? ivory : thin ? blue : "#fcb451"}
            fillOpacity=".87"
            stroke={bee ? dark : ivory}
            strokeWidth=".55"
          />
        </g>
      ))}
    </>
  );
  return fly(
    art,
    [-49, 15, -26, 0.46],
    [-4, -3, 14, 1],
    [49, -25, -31, 0.52],
    0.22,
    0.45,
    true,
  );
}
function sound(
  cue:
    | "score"
    | "notes"
    | "stringsong"
    | "chime"
    | "sound"
    | "waveform"
    | "beat"
    | "pipes",
) {
  if (cue === "notes" || cue === "score" || cue === "stringsong")
    return (
      <>
        {cue !== "notes" &&
          series(cue === "score" ? 5 : 4, (i) =>
            draw(
              `M-52 ${i * 2 + 10}c44 -51 59 20 109 -26`,
              i % 2 ? ivory : gold,
              0.235 + i * 0.02,
              0.36,
              0.48,
            ),
          )}
        {series(cue === "stringsong" ? 2 : 4, (i) =>
          fly(
            <path
              d="M0 0v-10l7 -2v10c-1 4 -7 3 -5 0q1 -2 4 -1v-6l-5 1v9c-1 4 -7 3 -5 0q1 -2 4 -1"
              fill={i % 2 ? gold : ivory}
              {...inkStroke}
            />,
            [-32 + i * 17, 8, -20, 0.4],
            [-26 + i * 17, i % 2 ? -11 : 1, 12, 0.87],
            [3 + i * 16, -27, 34, 0.5],
            0.225 + i * 0.037,
            0.32,
          ),
        )}
      </>
    );
  if (cue === "chime" || cue === "sound")
    return series(4, (i) => (
      <g transform={i % 2 ? "scale(-1 1)" : ""}>
        {draw(
          `M${8 + i * 4} -17 q${20 + i * 3} 17 0 34`,
          i < 2 ? ivory : gold,
          0.24 + i * 0.04,
          0.29,
          1.08,
        )}
      </g>
    ));
  return series(17, (i) => {
    const height =
      cue === "pipes"
        ? 9 + Math.abs(8 - i) * 2.1
        : 6 + Math.abs(seeds[i % 16]) * 0.53;
    return (
      <g transform={`translate(${(i - 8) * 4.1} 0)`}>
        {fly(
          <rect
            x="-1"
            y={cue === "pipes" ? -height : -height / 2}
            width="2"
            height={height}
            rx="1"
            fill={i % 3 === 0 ? ivory : cue === "beat" ? blue : gold}
          />,
          [0, 0, 0, 0.1],
          [0, 0],
          [0, 0, 0, 0.1],
          0.22 + (cue === "pipes" ? i * 0.01 : (i % 4) * 0.035),
          0.27,
        )}
      </g>
    );
  });
}
function light(cue: Cue) {
  switch (cue) {
    case "flame":
      return (
        <>
          {series(3, (i) =>
            fly(
              <path
                d="M0 0 Q-6 -3 0 -12 Q6 -2 0 0"
                fill={i === 0 ? gold : ivory}
                opacity=".85"
              />,
              [0, 0, -12, 0.57],
              [-0.6, 0, i === 1 ? -16 : 13, 1 - i * 0.17],
              [0, 0, 3, 0.62],
              0.24 + i * 0.085,
              0.23,
            ),
          )}
        </>
      );
    case "glimmer":
      return series(9, (i) =>
        fly(
          <ellipse rx={3 + i * 0.46} ry=".49" fill={i % 2 ? gold : ivory} />,
          [seeds[i] * 0.32, i * 3, 0, 0.1],
          [seeds[i] * 0.45, i * 3],
          [seeds[i] * 0.32, i * 3 + 2, 0, 0.24],
          0.21 + i * 0.024,
          0.225,
        ),
      );
    case "stars":
      return series(8, (i) =>
        star(
          seeds[i],
          seeds[i + 4] * 0.7,
          0.45 + (i % 3) * 0.19,
          0.22 + i * 0.032,
        ),
      );
    case "glint":
      return (
        <>
          {star(0, 0, 1.52, 0.245)}
          {star(9, -6, 0.62, 0.34)}
          {star(-7, 9, 0.48, 0.41)}
        </>
      );
    case "moon":
      return (
        <>
          {ring(0, 0, 18, 0.25, gold)}
          {star(-11, -9, 0.71, 0.36)}
          {star(13, 10, 0.42, 0.41)}
        </>
      );
    case "facets":
      return series(6, (i) => (
        <g transform={`rotate(${i * 60})`}>
          {fly(
            <path
              d="M0 -3L3 -21L-4 -28Z"
              fill={i % 2 ? blue : gold}
              opacity=".65"
            />,
            [0, 0, -65, 0.02],
            [0, 0, -7, 0.67],
            [0, -19, 20, 1],
            0.22 + i * 0.018,
            0.31,
          )}
          {star(0, -16, 0.69, 0.27 + i * 0.024)}
        </g>
      ));
    case "fireworks":
      return series(3, (j) => (
        <g transform={`translate(${[-23, 20, -3][j]} ${[2, -8, 17][j]})`}>
          {series(11, (i) => (
            <g transform={`rotate(${(i * 360) / 11})`}>
              {fly(
                <path
                  d="M0 0V6M0 10V11"
                  stroke={[gold, pink, ivory][j]}
                  strokeWidth="1.15"
                />,
                [0, 0, 0, 0.03],
                [0, -13],
                [0, -22, 5, 0.65],
                0.22 + j * 0.077,
                0.25,
              )}
            </g>
          ))}
        </g>
      ));
    case "flash":
      return series(5, (i) =>
        star(seeds[i], seeds[i + 3] * 0.4, 1.44, 0.2 + i * 0.05),
      );
    case "mirrorball":
      return (
        <>
          {series(12, (i) =>
            fly(
              <rect
                x="-1.4"
                y="-1.4"
                width="2.8"
                height="2.8"
                fill={i % 2 ? ivory : blue}
              />,
              [seeds[i] - 38, 0, 45],
              [seeds[i], seeds[15 - i] + 10, 170],
              [seeds[i] + 54, seeds[15 - i] + 14, 240],
              0.22 + (i % 4) * 0.04,
              0.29,
              true,
            ),
          )}
          {star(0, -9, 1.15, 0.24)}
        </>
      );
    case "rays":
      return series(9, (i) => (
        <g transform={`rotate(${i * 16 - 64})`}>
          {fly(
            <path
              d="M0 0 L-5 47 L5 47Z"
              fill={ivory}
              opacity={i % 2 ? 0.16 : 0.36}
            />,
            [0, 0, 21, 0.14],
            [0, 0, 4, 0.78],
            [0, 0, -12, 1.5],
            0.225,
            0.4,
          )}
        </g>
      ));
    case "beacon":
    case "flicker":
    case "shaft":
    case "lasers":
    case "spot": {
      const count = cue === "lasers" ? 6 : cue === "spot" ? 2 : 1;
      return series(count, (i) => {
        const beam = cue === "beacon" || cue === "flicker",
          angle = beam ? -90 : cue === "shaft" ? 27 : 0;
        const side = i % 2 ? 1 : -1;
        const tilt = cue === "lasers" ? i * 17 - 42 : angle;
        const spread = cue === "shaft" ? 8 : beam ? 16 : 31;
        return (
          <g
            transform={`translate(${cue === "spot" ? side * 30 : 0} ${cue === "spot" ? -76 : 0})`}
          >
            {fly(
              <path
                d={
                  cue === "lasers"
                    ? "M0 0L-2 170H2Z"
                    : beam
                      ? "M0 0L123 20 123 -20Z"
                      : "M0 0L-16 120 H18Z"
                }
                fill={cue === "lasers" ? [blue, pink, ivory][i % 3] : ivory}
                opacity={cue === "lasers" ? 0.57 : 0.32}
              />,
              [0, 0, beam ? spread : tilt - side * spread, 0.8],
              [0, 0, beam ? 0 : tilt + side * spread * 0.62],
              [0, 0, beam ? -spread : tilt + side * spread],
              0.225,
              0.405,
            )}
          </g>
        );
      });
    }
    default:
      return null;
  }
}
const paths = {
  heartbeat:
    "M-48 0H-30L-25 -5 -21 0H-14L-9 10 -3 -20 3 21 9 -7 14 0H22L28 -4 32 0H49",
  heart: "M0 21C-56 -12 -15 -33 0 -11 C22 -37 48 -9 0 21",
  ink: "M-33 10 Q-20 -21 20 -13Q45 -6 15 7Q-18 25 -34 4",
  handwriting:
    "M-41 6Q-10 -25 -19 -3C-28 15 -8 -9 -6 -3S-15 11 2 -3Q8 -6 7 0C11 9 23 -20 13 -13S0 8 18 2L38 -3M-34 13L33 8",
  blueprint:
    "M-43 22H42 M-32 26V-8L-5 -23 27 -8V23M-32 -8L1 3 27 -8M1 3V24M-16 22V2L-5 6V22 M-40 -5L-5 -24 36 -4",
  stitch:
    "M-43 0L-35 -8 -27 0 -35 8 -43 0 -17 0 -9 -8 -1 0 -9 8 -17 0 9 0 17 -8 25 0 17 8 9 0H42",
  thread: "M-54 15C-28 -27 -1 29 21 0C33 -21 9 -25 -2 -5C-21 26 18 4 54 -11",
  ribbon: "M-57 15C-18 -26 18 32 28 1S-14 -33 -14 -7S19 15 58 -12",
  spiral:
    "M0 0C8 -11 17 10 0 11S-21 -10 -4 -15C21 -25 36 15 6 22S-39 6 -29 -19",
  wake: "M-9 -23Q-6 -1 -43 16 M10 -21Q5 -2 42 21 M-10 -6 Q-21 18 -48 24 M11 -4 Q23 19 47 29",
  slalom: "M20 -47C-57 -14 48 -7 2 15S-17 42 6 54",
  trail: "M-18 42C37 31 -48 1 4 -5S-11 -28 30 -39",
  speed: "M-55 -13 H13M-32 -6H48M-58 5H-11M-15 15H54",
  grid: "M-52 -20L-19 20M-31 -26L0 22M0 -22L32 20M25 -21L52 16M-53 20L47 -8M-30 27L55 3M-49 4L38 -24",
  network: "M-42 12L-25 -17 9 9 32 -14 42 10 9 9 -13 21 -42 12 0 -23 32 -14",
  current: "M-54 16H-32L-9 -7H11L30 10H40 M-54 7H-36L-13 -16H18L36 0H53",
  chart: "M-37 18L-21 5 -11 10 6 -7 14 -5 39 -24 28 -23 M39 -24L35 -13",
  bolt: "M7 -28L-14 3H-2L-10 27L18 -6H5L14 -28Z",
  steps: "M-39 20H-22V10H-8V0H6V-10H21V-20H38",
  paint: "M-44 4Q-7 -26 39 -15L-36 13Q7 -4 42 -3L-9 18",
  polish: "M-20 23C-23 -1 -22 -21 -7 -23Q13 -25 19 19",
  castle:
    "M-38 20V-11L-28 -24 -20 -10 V5 H-9V-19L0 -36 9 -19V5H20V-10L29 -24 38 -11V20H6V11Q0 3 -6 11V20H-38",
  parcel:
    "M-28 -12L-6 -24 29 -15 7 -3 -28 -12 V14 L7 25V-3 M7 25L29 13 V-15 M-16 -19L18 -9V0",
  rope: "M-30 -54Q-36 5 -6 15C38 34 31 -22 14 -16C-17 -6 -14 39 29 47",
  treasure:
    "M-47 15C-8 12 -18 -27 0 -17S-7 11 19 4L33 -1M23 -11L40 9M24 10L42 -11",
  columns:
    "M-40 20H40 M-36 -14L0 -27 36 -14H-36M-29 17V-10M-16 17V-10M-3 17V-10M10 17V-10M23 17V-10",
} as const;
function lineArt(cue: keyof typeof paths) {
  const thick = cue === "paint" || cue === "polish",
    thread = cue === "thread" || cue === "stitch";
  const color = thick
    ? pink
    : thread
      ? foil
      : cue === "current" || cue === "network"
        ? blue
        : ivory;
  return (
    <>
      {draw(paths[cue], thick ? foil : dark, 0.23, 0.39, thick ? 6 : 1.04)}
      {draw(paths[cue], color, 0.244, 0.403, thick ? 4.7 : 0.6)}
      {cue === "network" &&
        [
          [-42, 12],
          [-25, -17],
          [9, 9],
          [32, -14],
          [42, 10],
        ].map(([x, y], i) => (
          <g key={i}>{star(x, y, 0.5, 0.24 + i * 0.044)}</g>
        ))}
      {cue === "chart" &&
        series(5, (i) =>
          fly(
            <rect
              width="7"
              y={-7 - i * 4}
              height={7 + i * 4}
              fill={gold}
              opacity=".6"
            />,
            [-30 + i * 14, 22, 0, 0.1],
            [-30 + i * 14, 22],
            [-30 + i * 14, 22],
            0.22 + i * 0.034,
            0.29,
          ),
        )}
    </>
  );
}
const sport = {
  kick: [
    [-51, 17, 0, 0.43],
    [-4, -3, 180, 1.05],
    [32, -34, 410, 0.48],
  ],
  throw: [
    [-39, 23, 0, 1],
    [-4, -21, 150, 0.74],
    [46, -11, 310, 0.45],
  ],
  volley: [
    [-52, 16, 0, 1.2],
    [-7, -31, 90, 1],
    [49, 23, 220, 0.61],
  ],
  bounce: [
    [-51, -26, 0, 0.51],
    [6, 9, 180, 0.7],
    [52, -28, 320, 0.49],
  ],
  serve: [
    [49, -18, 0, 0.67],
    [3, 12, 220, 0.78],
    [-53, 8, 386, 0.41],
  ],
  golf: [
    [-45, 11, 0, 0.9],
    [-6, -28, 90, 0.52],
    [33, -3, 170, 0.15],
  ],
  hoop: [
    [-44, 26, 0, 1.16],
    [-16, -24, 169, 1.42],
    [3, 28, 270, 1.16],
  ],
} satisfies Record<string, [Pose, Pose, Pose]>;
function ball(cue: keyof typeof sport) {
  const [a, b, c] = sport[cue];
  // Horizontal speed is independent of gravity. At a bounce the two
  // quadratic segments meet at maximum vertical speed, not at an apex.
  const bounce = cue === "bounce" || cue === "serve";
  const height = {
    ...time(0.23, 0.375),
    "--launch": a[1] + "px",
    "--contact": b[1] + "px",
    "--end": c[1] + "px",
  } as CSSProperties;
  const color =
    cue === "hoop" || cue === "bounce"
      ? "#fc8634"
      : cue === "serve"
        ? "#e9ff60"
        : ivory;
  return (
    <>
      {draw(
        `M${a[0]} ${a[1]} Q${(a[0] + b[0]) / 2} ${bounce ? a[1] : b[1]} ${b[0]} ${b[1]} Q${(b[0] + c[0]) / 2} ${bounce ? c[1] : b[1]} ${c[0]} ${c[1]}`,
        ivory,
        0.23,
        0.36,
        0.48,
      )}
      <g className={s.gravity} data-bounce={bounce || undefined} style={height}>
        {fly(
          <>
            <circle r="4.3" fill={color} {...inkStroke} />
            {cue === "kick" ? (
              <path
                d="M0 -2L2 0 1 2H-1L-2 0Z M-4 -1L-2 -3 -3 0 M3 -2L4 0 3 1M-1 4H1L0 3"
                fill={dark}
              />
            ) : (
              <path
                d="M-3 -3Q2 0 -3 3 M2 -3Q-2 0 2 3"
                stroke={cue === "hoop" ? dark : gold}
                strokeWidth=".52"
              />
            )}
          </>,
          [a[0], 0, a[2], a[3]],
          [b[0], 0, b[2], b[3]],
          [c[0], 0, c[2], c[3]],
          0.23,
          0.375,
          true,
        )}
      </g>
      {bounce && ring(b[0], b[1], 11, 0.39, ivory, 0.32)}
    </>
  );
}
function action(cue: Cue): ReactNode {
  if (Object.hasOwn(paths, cue)) return lineArt(cue as keyof typeof paths);
  if (Object.hasOwn(sport, cue)) return ball(cue as keyof typeof sport);
  switch (cue) {
    case "leaves":
    case "petals":
    case "blossom":
    case "rain":
    case "snow":
    case "sprinkles":
    case "streamers":
      return falling(cue);
    case "bee":
    case "dragonfly":
    case "butterfly":
      return critter(cue);
    case "pollen":
    case "fireflies":
    case "embers":
    case "bubbles":
    case "dust":
      return air(cue);
    case "beat":
    case "score":
    case "notes":
    case "waveform":
    case "stringsong":
    case "pipes":
    case "chime":
    case "sound":
      return sound(cue);
    case "hairline":
      return draw("M-48 18H48", foil, 0.14, 0.29, 0.4);
    case "arch":
      return series(3, (i) =>
        draw(
          `M${-32 + i * 7} 40V-6a${32 - i * 7} ${32 - i * 7} 0 0 1 ${64 - i * 14} 0V40`,
          i === 1 ? ivory : gold,
          0.234 + i * 0.052,
          0.3,
          0.43,
        ),
      );
    case "maple":
      return series(5, (i) =>
        fly(
          <path
            d="M0 10V4L-6 6L-5 3L-9 -1L-5 -2L-5 -5L-2 -3L0 -10L2 -3L5 -5L5 -2L9 -1L5 3L6 6L0 4"
            fill={i % 2 ? "#efb743" : "#b74317"}
            stroke={gold}
            strokeWidth=".42"
          />,
          [seeds[i], -35, 40, 0.44],
          [seeds[i] - 13, i * 6, 110 + i * 34, 0.69],
          [seeds[i] + 4, 44, 235, 0.41],
          0.214 + i * 0.04,
          0.35,
          true,
        ),
      );
    case "spokes":
      return fly(
        <>
          {series(9, (i) => (
            <path
              d="M0 -3V-17L4 -16"
              stroke={ivory}
              strokeWidth=".65"
              transform={`rotate(${i * 40})`}
            />
          ))}
          <circle r="17" stroke={gold} strokeWidth="1.3" />
        </>,
        [-47, 9, -45, 0.62],
        [0, 2, 130],
        [56, -21, 330, 1.3],
        0.22,
        0.39,
        true,
      );
    case "melt":
      return series(6, (i) =>
        fly(
          <path
            d="M0 -6V6M-5 -3L5 3M5 -3L-5 3"
            stroke={ivory}
            strokeWidth="1.12"
          />,
          [seeds[i], -32, 0, 0.4],
          [seeds[i] + 7, i * 4, 90, 0.8],
          [seeds[i], i * 4 + 7, 120, 0.02],
          0.22 + i * 0.035,
          0.28,
          true,
        ),
      );
    case "compass":
      return (
        <>
          {ring(0, 0, 20, 0.25, gold)}
          {fly(
            <path
              d="M0 -16L3 1L0 16L-3 -1Z"
              stroke={ivory}
              strokeWidth=".7"
              fill="#c9543b"
            />,
            [0, 0, -128],
            [0, 0, 42],
            [0, 0, 26],
            0.21,
            0.41,
          )}
        </>
      );
    case "surf":
      return series(4, (i) =>
        fly(
          <path
            d="M-65 0q12 -10 28 -3t28 0t28 0t28 0t28 0"
            stroke={i % 2 ? ivory : blue}
            strokeWidth={i % 2 ? 1.13 : 0.64}
          />,
          [-22, i * 4],
          [0, i * 4 - 7],
          [27, i * 4 - 12],
          0.215 + i * 0.05,
          0.29,
          true,
        ),
      );
    case "swallows":
    case "gulls":
    case "flock":
      return series(cue === "swallows" ? 2 : cue === "gulls" ? 3 : 7, (i) => {
        const k = cue === "flock" ? 0.32 : cue === "swallows" ? 0.78 : 1;
        return fly(
          <path
            className={s.soar}
            d={
              cue === "swallows"
                ? "M-14 -4Q-4 -5 0 1Q4 -6 15 -7L2 2L5 8L0 5L-5 9L-2 2Z"
                : wing
            }
            fill={cue === "gulls" ? ivory : dark}
            stroke={cue === "gulls" ? dark : ivory}
            strokeWidth=".36"
          />,
          [-56, 7 + i * 3, 11, k],
          [seeds[i] * 0.42, -i * 4, -18, k],
          [52, cue === "gulls" ? 5 : -34, 7, k * 0.43],
          0.21 + i * 0.024,
          0.35,
          true,
        );
      });
    case "birds":
    case "dove":
      return series(cue === "dove" ? 1 : 4, (i) => {
        const k = cue === "dove" ? 1.5 : 0.34 + i * 0.076;
        return fly(
          <path
            d={wing}
            className={s.soar}
            fill={cue === "dove" ? ivory : "#35404a"}
            stroke={ivory}
            strokeWidth=".42"
          />,
          [-56, 26 - i * 6, -21, k],
          [-15 + i * 11, i % 2 ? 7 : -4, -6, k],
          [64, -14 - i * 4, -16, k * 0.71],
          0.21 + i * 0.029,
          0.385,
          true,
        );
      });
    case "smoke":
    case "steam":
      return series(3, (i) =>
        fly(
          <path
            d="M0 0C11 -10 -10 -15 -1 -26Q5 -33 -1 -38Q9 -31 2 -24C-6 -15 14 -14 0 0"
            fill="#fffdf3"
            opacity={cue === "smoke" ? 0.6 : 0.79}
          />,
          [i * 4 - 4, 2, 6, 0.24],
          [i * 5 - 5, -4, i * 6 - 7, 0.63],
          [i * 6 - 10, cue === "smoke" ? -28 : -18, -18, 1.04],
          0.205 + i * 0.056,
          0.36,
          true,
        ),
      );
    case "drops":
      return (
        <>
          {ring(0, 0, 26, 0.24, ivory, 0.27)}
          {ring(0, 0, 16, 0.31, blue, 0.31)}
          {series(7, (i) =>
            fly(
              <path d={grain} fill={ivory} stroke={blue} strokeWidth=".39" />,
              [0, 0, 0, 0.24],
              [(i - 3) * 6, -8 - Math.abs(seeds[i]) * 0.51, i * 16 - 48, 0.62],
              [(i - 3) * 10, 2, 150, 0.37],
              0.245 + (i % 3) * 0.024,
              0.3,
            ),
          )}
        </>
      );
    case "seeds":
      return series(8, (i) =>
        fly(
          <path
            d="M0 0V-8M0 -7L-6 -10M0 -7L4 -11M0 -7L0 -12M0 -7L-3 -11 M-1 0L1 3"
            stroke={ivory}
            strokeWidth=".64"
          />,
          [-29, 11, 45, 0.11],
          [seeds[i] * 0.58, -i * 3, 40 - i * 7, 0.83],
          [44, -22 + seeds[i], 70, 0.54],
          0.215 + i * 0.017,
          0.36,
          true,
        ),
      );
    case "feather":
      return fly(
        <path d={plume} stroke={ivory} strokeWidth=".7" fill="#fff9e899" />,
        [-18, -28, -42, 0.6],
        [10, 0, 22, 1.14],
        [-9, 30, -32, 0.75],
        0.23,
        0.43,
        true,
      );
    case "sail":
      return (
        <>
          {fly(
            <path
              d="M0 4V-17L-11 0H-1M2 -11L10 0H2ZM-13 2L-8 6H8L12 2Z"
              fill={ivory}
              {...inkStroke}
            />,
            [-44, 5, -8, 0.6],
            [-4, -3, 8, 0.95],
            [46, 1, -7, 0.67],
            0.22,
            0.42,
            true,
          )}
          {draw("M-45 8 Q-31 6 -19 8T9 8T36 8")}
        </>
      );
    case "swans":
      return series(2, (i) => (
        <g transform={i ? "scale(-1 1)" : ""}>
          {fly(
            <path
              d="M-1 0Q-16 -7 -8 -17 Q-4 -21 0 -15 Q-10 -18 -3 -9 Q7 1 -2 5 Q-16 9 -26 -4 Q-16 1 -10 -1Z"
              fill={ivory}
              stroke={gold}
              strokeWidth=".34"
            />,
            [-22, 6, 9, 0.7],
            [0, 0],
            [1, 1, -2, 0.92],
            0.23,
            0.41,
          )}
        </g>
      ));
    case "mobile":
    case "bells":
    case "strings":
      return series(5, (i) => (
        <g transform={`translate(${(i - 2) * 15} -38)`}>
          {fly(
            <>
              <path d="M0 0V34" stroke={gold} strokeWidth=".6" />
              <path
                transform="translate(0 34)"
                d={
                  cue === "bells"
                    ? "M-6 7Q-4 5 -4 0A4 4 0 0 1 4 0Q4 5 6 7ZM-2 8H2Q0 12 -2 8"
                    : cue === "mobile"
                      ? "M0 -5L2 -1L7 0L3 3L4 8L0 5L-5 8L-3 3L-7 0L-2 -1Z"
                      : "M-2 0A2 2 0 1 0 2 0A2 2 0 1 0 -2 0"
                }
                fill={i % 2 ? ivory : gold}
                {...inkStroke}
              />
            </>,
            [0, 0, -22, 0.71],
            [0, 0, 14, 1 + (i % 2) * 0.29],
            [0, 0, -9, 1],
            0.21 + i * 0.03,
            0.35,
          )}
        </g>
      ));
    case "frames":
    case "scan":
    case "film":
      return (
        <>
          {series(cue === "film" ? 8 : 2, (i) =>
            fly(
              <rect
                x="-28"
                y="-19"
                width="56"
                height="38"
                stroke={ivory}
                strokeWidth=".8"
                rx="1"
              />,
              [cue === "film" ? -52 : 0, 0, 0, 1.6],
              [0, 0, 0, 1 - (i % 2) * 0.17],
              [cue === "film" ? 52 : 0, 0, 0, 0.82],
              0.21 + i * 0.036,
              cue === "film" ? 0.17 : 0.38,
              true,
            ),
          )}
          {cue === "scan" &&
            fly(
              <path d="M-32 0H32" stroke={blue} strokeWidth="1.25" />,
              [0, -23],
              [0, 0],
              [0, 23],
            )}
        </>
      );
    case "iris":
    case "shutter":
    case "grooves":
    case "bullseye":
    case "rings":
      return (
        <>
          {series(cue === "grooves" ? 7 : 3, (i) =>
            ring(
              0,
              0,
              cue === "bullseye" ? 22 - 6 * i : 11 + i * 4,
              0.225 + i * 0.026,
              i % 2 ? gold : ivory,
              cue === "rings" ? 0.33 : 1,
            ),
          )}
          {cue === "shutter" &&
            series(6, (i) => (
              <g transform={`rotate(${i * 60})`}>
                {fly(
                  <path
                    d="M-9 -26L20 -19L4 0H-5Z"
                    fill={dark}
                    opacity=".68"
                    stroke={ivory}
                    strokeWidth=".46"
                  />,
                  [0, -20, -52],
                  [0, -3],
                  [0, -26, 45],
                  0.208,
                  0.26,
                )}
              </g>
            ))}
          {cue === "iris" && star(-9, -7, 1.23, 0.35)}
        </>
      );
    case "arrow":
    case "meteor":
    case "rocket":
    case "planes":
    case "kite": {
      const d = {
        arrow: "M-37 0H7M-32 0L-39 -4H-33L-27 0L-33 4H-39L-32 0M6 -2L12 0L6 2Z",
        meteor: "M-42 0L0 -1Q4 0 0 1Z",
        planes: "M-13 -6L14 0L-13 7L-8 0L4 0L-10 2Z",
        kite: "M-6 1L0 -9L8 0L1 8Z M1 8 Q9 15 -1 18T0 29",
        rocket:
          "M-8 -3Q2 -6 11 0 Q2 6 -8 3L-13 6L-11 0L-13 -6Z M-15 -1L-23 0L-15 2",
      }[cue];
      const art = (
        <path
          d={d}
          fill={cue === "kite" ? gold : ivory}
          stroke={cue === "meteor" ? ivory : foil}
          strokeWidth=".62"
        />
      );
      if (cue === "arrow")
        return fly(art, [-86, -23, 14], [0, 0, 14], [0, 0, 13], 0.213, 0.35);
      if (cue === "kite")
        return fly(
          art,
          [-33, 31, -22, 0.85],
          [0, -2, 16],
          [22, -37, -11, 0.7],
          0.216,
          0.45,
        );
      if (cue === "rocket")
        return fly(
          art,
          [-28, 49, -73, 0.68],
          [0, 0, -49],
          [43, -77, -78, 1.4],
          0.212,
          0.39,
          true,
        );
      return fly(
        art,
        [-63, 30, -26, 0.6],
        [0, 0, -22],
        [70, -38, -33, 0.6],
        0.25,
        0.36,
        true,
      );
    }
    case "caps":
    case "balloons":
    case "lanterns":
      return series(5, (i) => {
        const cap = cue === "caps",
          lantern = cue === "lanterns";
        const art = cap ? (
          <path
            d="M-12 0L0 -6L12 0L0 5Z M-7 4L0 7L7 4V8Q0 13 -7 8Z M10 1V9"
            fill="#273046"
            stroke={gold}
            strokeWidth=".62"
          />
        ) : (
          <>
            <rect
              x="-6"
              y="-9"
              width="12"
              height="16"
              rx={lantern ? 3 : 6}
              fill={lantern ? "#ffb444" : confetti[i % 4]}
              stroke={ivory}
              strokeWidth=".52"
            />
            <path
              d={lantern ? "M-4 6L0 0L4 6Z" : "M0 7Q-3 13 0 17T1 27"}
              stroke={ivory}
              strokeWidth=".6"
              fill={lantern ? ivory : "none"}
            />
          </>
        );
        return fly(
          art,
          [seeds[i], 39, -21, 0.5],
          [seeds[i], seeds[i + 5] * 0.52, cap ? i * 41 : 7, 0.93],
          [seeds[i] + 12, cap ? 29 : -51, cap ? 300 : -9, 0.55],
          0.22 + i * 0.035,
          0.35,
        );
      });
    case "paws":
    case "tracks":
      return series(6, (i) => (
        <g
          transform={`translate(${(i - 3) * 12} ${(i % 2) * 12 - i * 7 + 11}) rotate(51)`}
        >
          {fly(
            <path
              fill={ivory}
              stroke={foil}
              strokeWidth=".48"
              d={
                cue === "paws"
                  ? "M-4 1Q0 -5 4 1T0 5Q-6 7 -4 1M-7 -2a2 2 0 1 0 4 0a2 2 0 1 0 -4 0M-2 -5a2 2 0 1 0 4 0a2 2 0 1 0 -4 0M3 -2a2 2 0 1 0 4 0a2 2 0 1 0 -4 0"
                  : "M-3 -5Q0 -10 3 -5L2 1H-2ZM-2 3H2V6H-2Z"
              }
            />,
            [0, 0, 0, 0.52],
            [0, 0, 0, 0.84],
            [0, 0],
            0.218 + i * 0.048,
            0.19,
          )}
        </g>
      ));
    case "cogs":
    case "wheel":
    case "clock":
      return series(cue === "cogs" ? 2 : 1, (i) => (
        <g
          transform={
            cue === "cogs"
              ? i
                ? "translate(15 -7) scale(.64)"
                : "translate(-10 2)"
              : ""
          }
        >
          {fly(
            <>
              <circle r="16" stroke={ivory} strokeWidth="1.13" />
              <circle r="2" fill={gold} />
              {series(12, (n) => (
                <path
                  key={n}
                  d={
                    cue === "wheel"
                      ? "M0 0V16"
                      : cue === "clock"
                        ? "M0 -15v3"
                        : "M0 -15v-4"
                  }
                  transform={`rotate(${n * 30})`}
                  stroke={gold}
                  strokeWidth={cue === "wheel" ? 0.5 : 1.55}
                />
              ))}
              {cue === "clock" && (
                <path d="M0 -11V0H8" stroke={ivory} strokeWidth="1.53" />
              )}
            </>,
            [0, 0, 0, 0.83],
            [0, 0, i ? -110 : 72],
            [0, 0, i ? -300 : 202],
            0.22,
            0.402,
            true,
          )}
        </g>
      ));
    case "atoms":
    case "planets":
      return series(3, (i) => (
        <g transform={`rotate(${i * 60})`}>
          {fly(
            <ellipse rx="25" ry="9" stroke={ivory} strokeWidth=".65" />,
            [0, 0, 28, 0.41],
            [0, 0],
            [0, 0, -16, 1.08],
            0.23,
            0.39,
          )}
          {fly(
            <circle r={cue === "planets" ? 5 : 2.4} fill={confetti[i]} />,
            [-25, 0],
            [0, i % 2 ? 9 : -9],
            [26, 0],
            0.207 + i * 0.048,
            0.31,
          )}
        </g>
      ));
    case "sprout":
      return (
        <>
          {draw("M0 16 Q-6 2 4 -24", ivory)}
          {series(5, (i) => (
            <g transform={`translate(0 ${7 - i * 6})`}>
              {fly(
                <path
                  d={leaf}
                  fill="#b5d46d"
                  stroke={ivory}
                  strokeWidth=".52"
                />,
                [0, 0, 0, 0.06],
                [i % 2 ? 6 : -6, -4, i % 2 ? 45 : -59, 1.28],
                [i % 2 ? 7 : -7, -6, i % 2 ? 42 : -57, 1.35],
                0.24 + i * 0.047,
                0.21,
              )}
            </g>
          ))}
        </>
      );
    case "pixels":
    case "dice":
    case "domino":
      return series(9, (i) => {
        const pixel = cue === "pixels",
          die = cue === "dice",
          x = seeds[i],
          y = seeds[i + 2];
        if (die && i > 1) return null;
        return fly(
          <>
            <rect
              x="-5"
              y="-5"
              width="10"
              height={pixel || die ? 10 : 17}
              rx={pixel ? 0 : 1.4}
              stroke={ivory}
              strokeWidth=".5"
              fill={pixel ? confetti[i % 4] : die ? "#c64032" : dark}
            />
            {!pixel &&
              series(2 + (i % 4), (j) => (
                <circle
                  cx={j % 2 ? 2 : -2}
                  cy={Math.floor(j / 2) * 3 - 2}
                  r="1"
                  fill={ivory}
                />
              ))}
          </>,
          pixel
            ? [0, 0, 0, 0.06]
            : die
              ? [x, 23, 20]
              : [(i - 4) * 10, 0, 0, 0.45],
          pixel
            ? [x, y, 0, 0.7]
            : die
              ? [i * 19 - 9, -11, 156, 1.33]
              : [(i - 4) * 10, 0, 25, 0.75],
          pixel
            ? [x * 2, y * 2, 0, 0.18]
            : die
              ? [i * 20 - 10, 7, 368]
              : [(i - 4) * 10, 3, 87, 0.66],
          0.231 + i * 0.028,
          0.36 - i * 0.02,
        );
      });
    case "flags":
    case "rainbow":
      return (
        <>
          {cue === "flags"
            ? draw("M-55 -13 Q0 16 55 -13")
            : series(5, (i) =>
                draw(
                  `M${-40 + i * 3} 18Q0 ${-51 + i * 6} ${40 - i * 3} 18`,
                  [pink, gold, ivory, blue, foil][i],
                  0.22 + i * 0.032,
                  0.31,
                  2.4,
                ),
              )}
          {cue === "flags" &&
            series(9, (i) => (
              <g
                transform={`translate(${(i - 4) * 11} ${1 - (i - 4) ** 2 * 0.56})`}
              >
                {fly(
                  <path d="M-5 0H5L0 11Z" fill={confetti[i % 4]} />,
                  [0, 0, -28, 0.24],
                  [0, 0, 9],
                  [0, 0, -7],
                  0.224 + i * 0.021,
                  0.27,
                )}
              </g>
            ))}
        </>
      );
    case "pages":
      return series(5, (i) =>
        fly(
          <path
            d="M-9 -7Q0 -5 8 -7V8Q-4 11 -9 6Z M-6 -3H5M-6 0H3M-6 3H4"
            stroke={foil}
            strokeWidth=".45"
            fill={ivory}
          />,
          [-29, 24, 7, 0.2],
          [-16 + i * 8, i % 2 ? -6 : 4, 28 - i * 11, 0.8],
          [41, -48, 98, 0.45],
          0.23 + i * 0.028,
          0.32,
          true,
        ),
      );
    case "break":
      // Keep the rebound inside the projected trapezoid of the pool table.
      return (
        <>
          {fly(
            <circle r="2.3" fill={ivory} {...inkStroke} />,
            [-24, 14],
            [-9, 6],
            [1, 1],
            0.2,
            0.15,
            true,
          )}
          {series(6, (i) => {
            const [x, y] = [
              [-30, 8],
              [-18, 2],
              [-9, 11],
              [9, 4],
              [17, 0],
              [-13, 6],
            ][i];
            return fly(
              <>
                <circle
                  r="2.1"
                  fill={[gold, blue, pink, ivory, "#ec6d43", "#7681a7"][i]}
                  {...inkStroke}
                />
                <circle cx="-.7" cy="-.7" r=".55" fill="white" />
              </>,
              [0, 0],
              [x * 0.69, y * 0.69],
              [x, y],
              0.33,
              0.24,
            );
          })}
        </>
      );
    case "strike":
      return series(6, (i) => {
        const angle = (i - 2.5) * 24;
        return fly(
          <path d="M0 -10 L-1 -26 L1 -23Z" fill={i % 2 ? ivory : gold} />,
          [0, 0, angle, 0.1],
          [0, 0, angle, 1.3],
          [0, -3, angle, 1.9],
          0.239 + i * 0.012,
          0.26,
        );
      });
    case "clash":
    case "burst":
    case "balls":
      return series(9, (i) => (
        <g transform={`rotate(${i * 40})`}>
          {fly(
            cue === "balls" ? (
              <circle
                r="3"
                fill={confetti[i % 4]}
                stroke={ivory}
                strokeWidth=".4"
              />
            ) : (
              <path d="M0 0L-2 -12L2 -19Z" fill={i % 2 ? gold : ivory} />
            ),
            [0, 0, 0, 0.05],
            [0, -12 - (i % 3) * 6],
            [0, -51, 0, 0.61],
            0.24 + (i % 3) * 0.03,
            0.29,
          )}
        </g>
      ));
    case "hammer":
      return (
        <>
          {fly(
            <path
              d="M-4 -11H4V10H-4Z M4 0H29"
              stroke={gold}
              strokeWidth="2"
              fill={dark}
            />,
            [-8, -24, 67],
            [0, 0, -5],
            [1, -4, -12],
            0.21,
            0.37,
          )}
          {ring(0, 10, 26, 0.39, gold, 0.19)}
        </>
      );
    case "crane":
      return (
        <>
          {draw(
            "M-42 -27 H37M-19 -41V32 M-41 -27L-19 -41L36 -27 M21 -27V4",
            gold,
            0.2,
            0.4,
            1.35,
          )}
          {fly(
            <rect
              x="-10"
              width="20"
              height="11"
              fill={gold}
              stroke={dark}
              strokeWidth=".5"
            />,
            [21, 26],
            [21, 4],
            [21, -16],
            0.27,
            0.34,
          )}
        </>
      );
    case "tape":
      return series(2, (i) => (
        <g transform={i ? "scale(-1 1)" : ""}>
          {fly(
            <path
              d="M0 0Q-12 8 -34 3T-68 5M-22 8Q-45 3 -61 11"
              stroke={ivory}
              strokeWidth=".95"
            />,
            [0, 0],
            [0, 1],
            [-28, 8, -11],
            0.245,
            0.32,
          )}
          {fly(
            <path d="M0 0L-3 -7L2 -1L4 -11" stroke={gold} strokeWidth="1.2" />,
            [0, 0, 0, 0.1],
            [0, -1],
            [-18, -9, 34],
            0.25,
            0.25,
          )}
        </g>
      ));
    case "hourglass":
      return (
        <>
          {draw(
            "M-11 -18H11C10 -3 -10 6 -11 18H11C10 8 -9 -6 -11 -18Z",
            gold,
            0.22,
            0.38,
            1.2,
          )}
          {fly(
            <path
              d="M0 0V13L-7 16H7L0 13"
              stroke={ivory}
              strokeWidth="1"
              fill={gold}
            />,
            [0, -10, 0, 0.14],
            [0, 0],
            [0, 0],
            0.3,
            0.28,
          )}
        </>
      );
    case "cursor":
      return (
        <>
          {fly(
            <path
              d="M0 0L2 19L6 14L11 21L15 18L9 11L17 10Z"
              fill={ivory}
              stroke={dark}
              strokeWidth=".82"
            />,
            [-32, 30],
            [0, 0],
            [10, 1],
            0.2,
            0.37,
          )}
          {ring(0, 0, 17, 0.36, blue)}
        </>
      );
    case "poles":
      return series(2, (i) => (
        <g transform={i ? "scale(-1 1)" : ""}>
          {fly(
            <path
              d="M0 -6H30V6H0Z"
              fill={i ? blue : pink}
              stroke={ivory}
              strokeWidth=".62"
            />,
            [51, 0],
            [2, 0],
            [28, 0],
          )}
          {draw("M0 -9Q15 -30 29 -15")}
        </g>
      ));
    default:
      return light(cue);
  }
}
export function SceneAction({
  direction,
  accent,
}: {
  direction: Direction;
  accent: string;
}) {
  const [, cue, x, y, k, second, sx, sy] = direction;
  return (
    <svg
      className={s.action}
      data-action={cue}
      viewBox="0 0 100 200"
      preserveAspectRatio="none"
      focusable="false"
      aria-hidden
      style={{ "--gleam": accent } as CSSProperties}
    >
      <g transform={`translate(${x} ${2 * y}) scale(${k} ${Math.abs(k)})`}>
        {action(cue)}
      </g>
      {second && sx !== undefined && sy !== undefined && (
        <g transform={`translate(${sx} ${sy * 2}) scale(.72)`}>
          {action(second)}
        </g>
      )}
    </svg>
  );
}
