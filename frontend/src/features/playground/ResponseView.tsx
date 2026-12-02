"use client";

import { Check, Copy, Download } from "lucide-react";
import { useMemo, useState, type ReactNode } from "react";

import { StatusPill } from "@/components/StatusPill";
import { Button } from "@/components/ui/Button";
import { Segmented, type SegmentOption } from "@/components/ui/Segmented";
import { looksLikeXml, toXml } from "@/features/playground/code";
import { errorOf, formatBytes, type ClientReply } from "@/features/playground/clientCall";
import { summarizeAnswer, type SummaryContext } from "@/features/playground/summary";
import { SummaryView } from "@/features/playground/SummaryView";
import type { OperationResponse } from "@/types/client";

/** More than this many characters on screen makes the browser slow; the rest is in Download. */
const SHOWN_LIMIT = 1_000_000;

type View = "summary" | "data" | "xml" | "full";

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-0.5">
      <span className="text-[11px] text-ink-subtle">{label}</span>
      <span className="truncate font-mono text-[13px] text-ink tabular">{children}</span>
    </div>
  );
}

function success(reply: ClientReply): OperationResponse | null {
  const json = reply.json as Partial<OperationResponse> | undefined;
  return reply.ok && json && json.success === true && json.meta ? (json as OperationResponse) : null;
}

function render(reply: ClientReply, view: View): string {
  const body = success(reply);
  if (view === "summary") return "";
  if (view === "data" && body) return JSON.stringify(body.data, null, 2) ?? "null";
  if (view === "xml" && body) return toXml(body.data);
  return reply.json === undefined ? reply.text : JSON.stringify(reply.json, null, 2);
}

export function ResponseView({ reply, name, context }: { reply: ClientReply; name: string; context: SummaryContext }) {
  const body = success(reply);
  const error = errorOf(reply);
  const xml = useMemo(() => (body ? looksLikeXml(body.data) : false), [body]);
  const summary = useMemo(() => (body ? summarizeAnswer(context, body.data) : null), [body, context]);
  const [view, setView] = useState<View>(summary ? "summary" : body ? "data" : "full");
  const [copied, setCopied] = useState(false);
  const text = useMemo(() => render(reply, view), [reply, view]);
  const shown = text.length > SHOWN_LIMIT ? text.slice(0, SHOWN_LIMIT) : text;

  const options: SegmentOption<View>[] = [
    ...(summary ? [{ value: "summary" as const, label: "Summary" }] : []),
    ...(body ? [{ value: "data" as const, label: "Data (JSON)" }] : []),
    ...(xml ? [{ value: "xml" as const, label: "Data (XML)" }] : []),
    { value: "full", label: "Full response" },
  ];

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      setCopied(false);
    }
  }

  function download() {
    const isXml = view === "xml";
    const isJson = !isXml && (view === "data" || reply.json !== undefined);
    const blob = new Blob([text], { type: isXml ? "application/xml" : isJson ? "application/json" : "text/plain" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${name}-${reply.requestId ?? Date.now()}.${isXml ? "xml" : isJson ? "json" : "txt"}`;
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        <StatusPill tone={reply.ok ? "ok" : "error"}>
          HTTP {reply.status}
          {error ? ` · ${error.code}` : ""}
        </StatusPill>
        <div className="grid flex-1 grid-cols-[repeat(auto-fit,minmax(110px,1fr))] gap-x-6 gap-y-3">
          <Fact label="Time in browser">{(reply.ms / 1000).toFixed(2)} s</Fact>
          {body ? <Fact label="OBLIX latency">{body.meta.latency_ms} ms</Fact> : null}
          <Fact label="Supplier status">{body?.meta.supplier_status ?? (error?.details.supplier_status as number | undefined) ?? "—"}</Fact>
          {body ? <Fact label="Attempts">{body.meta.attempts}</Fact> : null}
          <Fact label="Size">{formatBytes(reply.bytes)}</Fact>
          <Fact label="Request id">{reply.requestId ?? "—"}</Fact>
        </div>
      </div>

      {error ? (
        <div className="flex flex-col gap-2 rounded-lg border border-err/25 bg-err/10 px-3 py-2.5 text-[13px]">
          <p className="text-err-text">
            <span className="font-mono">{error.code}</span>: {error.message}
          </p>
          {Object.keys(error.details).length ? (
            <dl className="grid grid-cols-[max-content_1fr] gap-x-4 gap-y-1">
              {Object.entries(error.details).map(([k, v]) => (
                <div key={k} className="contents">
                  <dt className="font-mono text-xs text-ink-subtle">{k}</dt>
                  <dd className="font-mono text-xs break-all text-ink">{typeof v === "string" ? v : JSON.stringify(v)}</dd>
                </div>
              ))}
            </dl>
          ) : null}
        </div>
      ) : null}

      <div className="flex flex-wrap items-center gap-2">
        <Segmented label="Response view" options={options} value={view} onChange={setView} />
        {view !== "summary" ? (
          <div className="ml-auto flex items-center gap-2">
            <Button icon={copied ? Check : Copy} onClick={() => void copy()}>
              {copied ? "Copied" : "Copy"}
            </Button>
            <Button icon={Download} onClick={download}>
              Download
            </Button>
          </div>
        ) : null}
      </div>
      {view === "summary" && summary ? <SummaryView result={summary} nights={context.nights} /> : null}
      {text.length > SHOWN_LIMIT ? (
        <p className="text-xs text-warn">
          Showing the first {SHOWN_LIMIT.toLocaleString()} of {text.length.toLocaleString()} characters. Download has all of it.
        </p>
      ) : null}
      {view === "xml" ? (
        <p className="text-xs text-ink-subtle">
          Rebuilt from the JSON OBLIX returns: the supplier&apos;s elements and attributes, not its exact bytes.
        </p>
      ) : null}
      {view !== "summary" ? (
        <pre className="max-h-[70vh] overflow-auto rounded-lg border border-line-field bg-sunken p-3 font-mono text-xs leading-relaxed whitespace-pre text-ink">
          {shown}
        </pre>
      ) : null}
    </div>
  );
}
