import type { CSSProperties } from "react";

/**
 * Decorative background for the sign-in page: the OBLIX ring repeated as orbits,
 * with client apps (round, accent) and suppliers (square, green) circling the core.
 * Pure CSS motion; hidden from assistive tech; still when reduced motion is on.
 */
type Dot = { angle: number; kind: "client" | "supplier" };
type Ring = { radius: number; seconds: number; reverse: boolean; dashed: boolean; dots: Dot[] };

const RINGS: Ring[] = [
  { radius: 300, seconds: 140, reverse: false, dashed: false, dots: [{ angle: 20, kind: "client" }, { angle: 140, kind: "client" }, { angle: 250, kind: "supplier" }] },
  { radius: 420, seconds: 190, reverse: true, dashed: true, dots: [{ angle: 75, kind: "supplier" }, { angle: 200, kind: "client" }, { angle: 310, kind: "client" }, { angle: 345, kind: "supplier" }] },
  { radius: 560, seconds: 240, reverse: false, dashed: false, dots: [{ angle: 10, kind: "client" }, { angle: 110, kind: "supplier" }, { angle: 170, kind: "client" }, { angle: 235, kind: "client" }, { angle: 290, kind: "supplier" }] },
  { radius: 720, seconds: 300, reverse: true, dashed: true, dots: [{ angle: 50, kind: "client" }, { angle: 130, kind: "client" }, { angle: 205, kind: "supplier" }, { angle: 265, kind: "client" }, { angle: 330, kind: "client" }] },
];

function dotStyle(radius: number, dot: Dot): CSSProperties {
  const a = (dot.angle * Math.PI) / 180;
  const size = dot.kind === "client" ? 7 : 9;
  return {
    left: `calc(50% + ${(radius * Math.cos(a)).toFixed(1)}px)`,
    top: `calc(50% + ${(radius * Math.sin(a)).toFixed(1)}px)`,
    width: size,
    height: size,
    margin: `-${size / 2}px 0 0 -${size / 2}px`,
  };
}

export function OrbitScene() {
  return (
    <div aria-hidden className="pointer-events-none absolute inset-0 overflow-hidden">
      {RINGS.map((ring) => (
        <div
          key={ring.radius}
          className={`orbit absolute top-1/2 left-1/2 rounded-full border ${ring.dashed ? "border-dashed border-line-soft" : "border-line-soft/70"}`}
          style={{
            width: ring.radius * 2,
            height: ring.radius * 2,
            margin: `-${ring.radius}px 0 0 -${ring.radius}px`,
            animationDuration: `${ring.seconds}s`,
            animationDirection: ring.reverse ? "reverse" : "normal",
          }}
        >
          {ring.dots.map((dot) => (
            <span
              key={dot.angle}
              className={`absolute shadow-[0_0_0_4px_var(--color-canvas)] ${dot.kind === "client" ? "rounded-full bg-accent" : "rounded-[2px] bg-ok"}`}
              style={dotStyle(ring.radius, dot)}
            />
          ))}
        </div>
      ))}
      <span className="orbit-ripple absolute top-1/2 left-1/2 -mt-[120px] -ml-[120px] size-[240px] rounded-full border border-accent/35" />
    </div>
  );
}
