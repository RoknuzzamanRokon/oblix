"use client";

import { useEffect, useLayoutEffect, useRef, type ReactNode, type RefObject } from "react";

import { cn } from "@/components/ui/cn";
import { ColorDot } from "@/features/traffic/trafficUi";

export type FlowNode = {
  key: string;
  title: string;
  titleMono?: boolean;
  color?: string;
  badge: ReactNode;
  meta: string;
  stat: ReactNode;
  tooltip?: string;
  selected?: boolean;
  onClick?: () => void;
};

/** One call to animate: from a left node, through OBLIX, to a right node (unless OBLIX blocked it). */
export type FlowPulse = { id: number; left: string; right: string; color: string; kind: "ok" | "failed" | "blocked" };

type Dot = { pulse: FlowPulse; el: SVGGElement; start: number; atCore: boolean };

const SVG_NS = "http://www.w3.org/2000/svg";
const FLIGHT_MS = 1700;
const FLASH_MS = 900;
const STEPS = ["verify token", "check scope", "decrypt credentials", "call supplier"];

export function FlowDiagram({
  left,
  right,
  moreLeft,
  moreRight,
  envLabel,
  queue,
  pollMs,
  paused,
  reduceMotion,
}: {
  left: FlowNode[];
  right: FlowNode[];
  moreLeft: number;
  moreRight: number;
  envLabel: string;
  queue: RefObject<FlowPulse[]>;
  pollMs: number;
  paused: boolean;
  reduceMotion: boolean;
}) {
  const wrapRef = useRef<HTMLDivElement>(null);
  const coreRef = useRef<HTMLDivElement>(null);
  const dotsRef = useRef<SVGGElement>(null);
  const wireCountRef = useRef<HTMLSpanElement>(null);
  const stepRefs = useRef<(HTMLDivElement | null)[]>([]);
  const nodeRefs = useRef(new Map<string, HTMLElement>());
  const pathRefs = useRef(new Map<string, SVGPathElement>());
  const pausedRef = useRef(paused);

  useEffect(() => {
    pausedRef.current = paused;
  }, [paused]);

  // Wires are drawn straight onto the <path> elements: measuring nodes needs the DOM anyway,
  // and it keeps layout passes from re-rendering the whole page.
  useLayoutEffect(() => {
    const wrap = wrapRef.current;
    if (!wrap) return;
    const draw = () => {
      const core = coreRef.current;
      if (!core) return;
      const fr = wrap.getBoundingClientRect();
      const cr = core.getBoundingClientRect();
      const cy = cr.top - fr.top + cr.height / 2;
      const cxL = cr.left - fr.left;
      const cxR = cr.right - fr.left;
      const route = (side: "L" | "R", nodes: FlowNode[]) =>
        nodes.forEach((n, k) => {
          const node = nodeRefs.current.get(`${side}:${n.key}`);
          const path = pathRefs.current.get(`${side}:${n.key}`);
          if (!node || !path) return;
          const r = node.getBoundingClientRect();
          const ny = r.top - fr.top + r.height / 2;
          const hy = cy + (k - (nodes.length - 1) / 2) * 12;
          if (side === "L") {
            const x1 = r.right - fr.left;
            const mx = (x1 + cxL) / 2;
            path.setAttribute("d", `M${x1},${ny} C${mx},${ny} ${mx},${hy} ${cxL},${hy}`);
          } else {
            const x2 = r.left - fr.left;
            const mx = (cxR + x2) / 2;
            path.setAttribute("d", `M${cxR},${hy} C${mx},${hy} ${mx},${ny} ${x2},${ny}`);
          }
        });
      route("L", left);
      route("R", right);
    };
    draw();
    const ro = new ResizeObserver(draw);
    ro.observe(wrap);
    return () => ro.disconnect();
  });

  // Animation loop. Reads only refs, moves SVG elements directly.
  useEffect(() => {
    if (reduceMotion) return;
    const dots: Dot[] = [];
    const timers = new Map<Element, ReturnType<typeof setTimeout>>();
    let raf = 0;
    let lastSpawn = 0;
    let coreStep = 0;
    let coreAt = 0;

    const flash = (el: Element | null | undefined, cls: string) => {
      if (!el) return;
      el.classList.remove("flow-hit", "flow-hit-bad", "flow-core-bad");
      el.classList.add(cls);
      clearTimeout(timers.get(el));
      timers.set(el, setTimeout(() => el.classList.remove(cls), FLASH_MS));
    };
    const lightCore = (now: number) => {
      if (now - coreAt < 90) return;
      coreAt = now;
      stepRefs.current.forEach((s, i) => s?.classList.toggle("on", i === coreStep));
      coreStep = (coreStep + 1) % STEPS.length;
    };
    const paint = (el: SVGGElement, color: string) => el.querySelectorAll("circle").forEach((c) => c.setAttribute("fill", color));
    const spawn = (pulse: FlowPulse, now: number) => {
      const g = dotsRef.current;
      const path = pathRefs.current.get(`L:${pulse.left}`);
      if (!g || !path?.isConnected) return;
      const el = document.createElementNS(SVG_NS, "g");
      const halo = document.createElementNS(SVG_NS, "circle");
      halo.setAttribute("r", "8");
      halo.setAttribute("opacity", "0.18");
      const dot = document.createElementNS(SVG_NS, "circle");
      dot.setAttribute("r", "3.6");
      el.append(halo, dot);
      paint(el, pulse.color);
      g.appendChild(el);
      dots.push({ pulse, el, start: now, atCore: false });
    };
    const place = (el: SVGGElement, path: SVGPathElement, t: number) => {
      const pt = path.getPointAtLength(path.getTotalLength() * Math.max(0, Math.min(1, t)));
      el.setAttribute("transform", `translate(${pt.x},${pt.y})`);
    };

    const loop = (now: number) => {
      const q = queue.current;
      if (!pausedRef.current && q.length > 0) {
        const gap = Math.max(70, Math.min(400, pollMs / q.length));
        if (now - lastSpawn > gap) {
          const next = q.shift();
          if (next) spawn(next, now);
          lastSpawn = now;
        }
      }
      for (let i = dots.length - 1; i >= 0; i--) {
        const d = dots[i];
        const p = (now - d.start) / FLIGHT_MS;
        const inbound = pathRefs.current.get(`L:${d.pulse.left}`);
        const outbound = d.pulse.kind === "blocked" ? undefined : pathRefs.current.get(`R:${d.pulse.right}`);
        if (!inbound?.isConnected) {
          d.el.remove();
          dots.splice(i, 1);
          continue;
        }
        if (p < 0.5) {
          place(d.el, inbound, p / 0.5);
          continue;
        }
        if (!d.atCore) {
          d.atCore = true;
          lightCore(now);
          if (d.pulse.kind === "blocked") {
            paint(d.el, "var(--color-err)");
            flash(coreRef.current, "flow-core-bad");
          }
        }
        if (!outbound?.isConnected) {
          // Blocked at OBLIX, or bound for a route not drawn: fade out at the core.
          place(d.el, inbound, 1);
          d.el.style.opacity = String(Math.max(0, 1 - (p - 0.5) / 0.25));
          if (p > 0.75) {
            d.el.remove();
            dots.splice(i, 1);
          }
          continue;
        }
        if (p < 1) {
          place(d.el, outbound, (p - 0.5) / 0.5);
          if (d.pulse.kind === "failed" && p > 0.9) paint(d.el, "var(--color-err)");
          continue;
        }
        flash(nodeRefs.current.get(`R:${d.pulse.right}`), d.pulse.kind === "ok" ? "flow-hit" : "flow-hit-bad");
        d.el.remove();
        dots.splice(i, 1);
      }
      if (wireCountRef.current) wireCountRef.current.textContent = `${dots.length} on the wire`;
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);
    return () => {
      cancelAnimationFrame(raf);
      dots.forEach((d) => d.el.remove());
      timers.forEach((t) => clearTimeout(t));
    };
  }, [reduceMotion, pollMs, queue]);

  const setNode = (id: string) => (el: HTMLElement | null) => {
    if (el) nodeRefs.current.set(id, el);
    else nodeRefs.current.delete(id);
  };
  const setPath = (id: string) => (el: SVGPathElement | null) => {
    if (el) pathRefs.current.set(id, el);
    else pathRefs.current.delete(id);
  };

  return (
    <div className="overflow-x-auto">
      <div
        ref={wrapRef}
        className="relative grid min-h-80 min-w-225 grid-cols-[250px_minmax(40px,1fr)_190px_minmax(40px,1fr)_300px] items-center px-4.5 py-5.5"
      >
        <svg className="pointer-events-none absolute inset-0 size-full overflow-visible" aria-hidden>
          {left.map((n) => (
            <path key={`L:${n.key}`} ref={setPath(`L:${n.key}`)} fill="none" stroke="var(--color-line-hover)" strokeWidth={1.5} />
          ))}
          {right.map((n) => (
            <path key={`R:${n.key}`} ref={setPath(`R:${n.key}`)} fill="none" stroke="var(--color-line-hover)" strokeWidth={1.5} />
          ))}
          <g ref={dotsRef} />
        </svg>

        <div className="relative z-1 col-start-1 flex flex-col gap-2">
          {left.map((n) => (
            <FlowCard key={n.key} node={n} nodeRef={setNode(`L:${n.key}`)} />
          ))}
          {moreLeft > 0 ? <span className="pl-1 text-[11.5px] text-ink-faint">+ {moreLeft} more — see the table below</span> : null}
        </div>

        <div
          ref={coreRef}
          className="flow-core relative z-1 col-start-3 flex flex-col items-center justify-center gap-1 self-stretch rounded-2xl border border-accent/45 bg-hub px-3 py-4.5 text-center"
        >
          <svg width="40" height="40" viewBox="0 0 40 40" aria-hidden>
            <circle
              className={cn(!reduceMotion && "flow-spin")}
              cx="20"
              cy="20"
              r="16"
              fill="none"
              stroke="var(--color-accent)"
              strokeWidth="2.5"
              strokeDasharray="80 21"
            />
            <circle cx="20" cy="20" r="6" fill="var(--color-accent)" />
          </svg>
          <b className="mt-2 mb-1.5 text-[13px] tracking-[0.2em]">OBLIX</b>
          {STEPS.map((s, i) => (
            <div
              key={s}
              ref={(el) => {
                stepRefs.current[i] = el;
              }}
              className="flow-step flex items-center gap-1.5 text-xs text-ink-subtle"
            >
              <i />
              {s}
            </div>
          ))}
          <span className="mt-3 rounded-full border border-accent/20 bg-accent/12 px-2.5 py-0.5 text-[11.5px] text-accent-text">{envLabel}</span>
          <span ref={wireCountRef} className="mt-1.5 font-mono text-[11px] text-ink-faint">
            {reduceMotion ? "animation off" : "0 on the wire"}
          </span>
        </div>

        <div className="relative z-1 col-start-5 flex flex-col gap-2">
          {right.map((n) => (
            <FlowCard key={n.key} node={n} nodeRef={setNode(`R:${n.key}`)} />
          ))}
          {moreRight > 0 ? (
            <span className="pl-1 text-[11.5px] text-ink-faint">
              + {moreRight} more route{moreRight > 1 ? "s" : ""} — see the table below
            </span>
          ) : null}
        </div>
      </div>
    </div>
  );
}

function FlowCard({ node, nodeRef }: { node: FlowNode; nodeRef: (el: HTMLElement | null) => void }) {
  return (
    <button
      ref={nodeRef}
      type="button"
      onClick={node.onClick}
      title={node.tooltip}
      className={cn(
        "flow-node block w-full min-w-0 rounded-[11px] border bg-raised px-3 py-2.25 text-left hover:border-line-hover",
        node.selected ? "border-accent ring-[3px] ring-accent/15" : "border-line",
      )}
    >
      <span className="flex items-center gap-2 overflow-hidden text-[13px] font-semibold whitespace-nowrap text-ink">
        {node.color ? <ColorDot color={node.color} /> : null}
        <span className={cn("truncate", node.titleMono && "font-mono")}>{node.title}</span>
        <span className="ml-auto flex-none">{node.badge}</span>
      </span>
      <span className="mt-0.75 block truncate font-mono text-[11px] text-ink-subtle">{node.meta}</span>
      <span className="mt-0.75 block truncate text-[11.5px] text-ink-subtle">{node.stat}</span>
    </button>
  );
}
