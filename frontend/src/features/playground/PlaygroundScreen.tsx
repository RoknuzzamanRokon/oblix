"use client";

import { Check, CircleStop, Copy, KeyRound, RotateCcw, Send } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useEffectEvent, useRef, useState, useSyncExternalStore } from "react";

import { Card } from "@/components/Card";
import { PageHeader } from "@/components/PageHeader";
import { PageFrame } from "@/components/shell/PageFrame";
import { Chips, EnvBadge } from "@/components/StatusPill";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorBanner, Loading } from "@/components/ui/Feedback";
import { Field, Select, TextArea, TextInput } from "@/components/ui/Field";
import { PasswordInput } from "@/components/ui/PasswordInput";
import { Segmented } from "@/components/ui/Segmented";
import { Switch } from "@/components/ui/Switch";
import { useAuth } from "@/features/auth/AuthProvider";
import { clientCall, errorOf, type ClientAuth, type ClientReply } from "@/features/playground/clientCall";
import { curlSnippet, prettyJson, pythonSnippet } from "@/features/playground/code";
import { ResponseView } from "@/features/playground/ResponseView";
import type { SummaryContext } from "@/features/playground/summary";
import { OPERATIONS, SUPPLIERS, supplierTemplate, type Operation, type Stay } from "@/features/playground/templates";
import { buildQuery, useApi } from "@/lib/hooks/useApi";
import type { Paginated } from "@/types/api";
import type { ClientConnection, ClientConnectionList, ClientMe } from "@/types/client";
import type { Token } from "@/types/governance";
import type { Client } from "@/types/registry";

/** Seconds the snippets wait: above the connection timeout (up to 90 s) and below nginx's 180 s. */
const CLIENT_TIMEOUT = 120;

type TokenCheck = { me: ClientMe; connections: ClientConnection[] | null; connectionsError: string | null };
type SupplierOption = { slug: string; name: string; operations: string[] | null; profile: string | null };
type Language = "python" | "curl";
/** A client's token, used by id through the admin session, or a pasted token. */
type TokenSource = "client" | "paste";

const noop = () => () => {};

function isoDay(offset: number): string {
  const d = new Date();
  d.setDate(d.getDate() + offset);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function splitIds(text: string): string[] {
  return text.split(/[\s,;]+/).filter(Boolean);
}

function count(text: string, min: number, max: number): number {
  const n = Number.parseInt(text, 10);
  return Number.isNaN(n) ? min : Math.min(max, Math.max(min, n));
}

/** Calls onTick with the seconds since the start, every 0.1 s, until the returned stop is called. */
function stopwatch(onTick: (seconds: number) => void): () => void {
  const started = performance.now();
  const timer = window.setInterval(() => onTick((performance.now() - started) / 1000), 100);
  return () => window.clearInterval(timer);
}

function failure(reply: ClientReply): string {
  const error = errorOf(reply);
  return error ? `${error.code}: ${error.message}` : `HTTP ${reply.status}`;
}

function supplierOptions(check: TokenCheck | null): SupplierOption[] {
  const connections = check?.connections;
  if (!connections?.length) return SUPPLIERS.map((s) => ({ slug: s.slug, name: s.name, operations: null, profile: null }));
  const seen = new Map<string, SupplierOption>();
  for (const c of [...connections].sort((a, b) => Number(b.selected) - Number(a.selected))) {
    if (!seen.has(c.supplier)) {
      seen.set(c.supplier, { slug: c.supplier, name: c.supplier_name, operations: c.operations, profile: c.profile_code });
    }
  }
  return [...seen.values()].sort((a, b) => a.name.localeCompare(b.name));
}

/**
 * The page renders in the browser only: it needs today's date and this site's address.
 * ?client=<id> (the client page's Playground button) starts on that client's own tokens.
 */
export function PlaygroundScreen() {
  const mounted = useSyncExternalStore(
    noop,
    () => true,
    () => false,
  );
  const clientId = Number(useSearchParams().get("client")) || null;
  return (
    <PageFrame crumbs={[{ label: "Playground" }]}>
      <PageHeader
        title="Playground"
        description="Send a client API request with a client token, as a client does, and see what the supplier answers."
      />
      {mounted ? <Playground key={clientId ?? "none"} clientId={clientId} /> : <Loading rows={6} label="Loading the playground" />}
    </PageFrame>
  );
}

function Playground({ clientId }: { clientId: number | null }) {
  const { can } = useAuth();
  // The server lets tokens.write call as a client's token; listing clients and tokens needs the reads.
  const canUseClientTokens = can("tokens.write") && can("tokens.read") && can("clients.read");
  const [source, setSource] = useState<TokenSource>(canUseClientTokens && clientId !== null ? "client" : "paste");
  const [pickedClient, setPickedClient] = useState(clientId === null ? "" : String(clientId));
  const [pickedToken, setPickedToken] = useState<number | null>(null);
  const listing = canUseClientTokens && source === "client";
  const clients = useApi<Paginated<Client>>(listing ? "/api/v1/admin/clients?page_size=100" : null);
  const tokens = useApi<Paginated<Token>>(
    listing && pickedClient ? `/api/v1/admin/clients/${pickedClient}/tokens${buildQuery({ active_only: "true", page_size: 100 })}` : null,
  );
  // useApi keeps the previous client's list while the next one loads: never offer those.
  const clientTokens = (tokens.data?.items ?? []).filter((t) => String(t.client_id) === pickedClient);
  const tokenId = source === "client" ? ((clientTokens.find((t) => t.id === pickedToken) ?? clientTokens[0])?.id ?? null) : null;

  const [token, setToken] = useState("");
  const auth: ClientAuth | null = source === "client" ? (tokenId === null ? null : { tokenId }) : token.trim() ? { token: token.trim() } : null;
  const [check, setCheck] = useState<TokenCheck | null>(null);
  const [checkError, setCheckError] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);
  const checkRun = useRef(0);

  const [supplier, setSupplier] = useState("");
  const [operation, setOperation] = useState<Operation>("availability");
  const [idsText, setIdsText] = useState("");
  const [checkIn, setCheckIn] = useState(() => isoDay(30));
  const [checkOut, setCheckOut] = useState(() => isoDay(31));
  const [roomsText, setRoomsText] = useState("1");
  const [adultsText, setAdultsText] = useState("2");
  const [edited, setEdited] = useState<string | null>(null);

  const [language, setLanguage] = useState<Language>("python");
  const [tokenInCode, setTokenInCode] = useState(false);
  const [copied, setCopied] = useState(false);

  const [sending, setSending] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [reply, setReply] = useState<{ reply: ClientReply; name: string; n: number; context: SummaryContext } | null>(null);
  const [sendError, setSendError] = useState<string | null>(null);
  const abort = useRef<AbortController | null>(null);
  const sent = useRef(0);

  const options = supplierOptions(check);
  const option = options.find((o) => o.slug === supplier) ?? options[0];
  const template = supplierTemplate(option.slug);
  const choices = template ? OPERATIONS.filter((op) => template.operations[op]) : OPERATIONS;
  const op = choices.includes(operation) ? operation : choices[0];
  const opTemplate = template?.operations[op];
  const allowed = option.operations === null || option.operations.includes(op);

  const ids = splitIds(idsText);
  const rooms = count(roomsText, 1, 9);
  const adults = count(adultsText, 1, 9);
  const days = Math.round((Date.parse(checkOut) - Date.parse(checkIn)) / 86_400_000);
  const dateError = Number.isNaN(days) || days < 1 ? "Check-out must be after check-in." : null;
  const stay: Stay = { ids, checkIn, checkOut, nights: Math.max(1, days || 1), rooms, adults };
  const generated = opTemplate ? prettyJson(opTemplate.build(stay)) : "{}";
  const bodyText = edited ?? generated;

  let body: Record<string, unknown> | null = null;
  let bodyError: string | null = null;
  try {
    const value: unknown = JSON.parse(bodyText);
    if (value && typeof value === "object" && !Array.isArray(value)) body = value as Record<string, unknown>;
    else bodyError = "The body must be a JSON object.";
  } catch (e) {
    bodyError = `The body is not valid JSON: ${(e as Error).message}`;
  }

  const path = `/api/v1/connections/${encodeURIComponent(option.slug)}/${op}`;
  const url = `${window.location.origin}${path}`;
  // A client's token is used by id: its value is not known here, so the code reads OBLIX_TOKEN.
  const snippetToken = source === "paste" && tokenInCode && token.trim() ? token.trim() : null;
  const snippet = body
    ? (language === "python" ? pythonSnippet : curlSnippet)({ url, token: snippetToken, body, timeout: CLIENT_TIMEOUT })
    : `# Fix the body first. ${bodyError ?? ""}`;
  const canSend = auth !== null && body !== null && !sending && (edited !== null || ids.length > 0);

  /** Forgets the last check, and drops the answer of one still running. */
  function clearCheck() {
    checkRun.current += 1;
    setCheck(null);
    setCheckError(null);
    setChecking(false);
  }

  function changeToken(value: string) {
    setToken(value);
    clearCheck();
  }

  function chooseSource(value: TokenSource) {
    setSource(value);
    clearCheck();
  }

  function chooseClient(value: string) {
    setPickedClient(value);
    setPickedToken(null);
    clearCheck();
  }

  function chooseSupplier(slug: string) {
    setSupplier(slug);
    setEdited(null);
  }

  function chooseOperation(value: Operation) {
    setOperation(value);
    setEdited(null);
  }

  async function checkToken(using: ClientAuth) {
    const run = ++checkRun.current;
    setChecking(true);
    setCheckError(null);
    setCheck(null);
    try {
      const me = await clientCall("/api/v1/client/me", using);
      if (run !== checkRun.current) return;
      if (!me.ok) {
        setCheckError(failure(me));
        return;
      }
      const list = await clientCall("/api/v1/client/connections", using);
      if (run !== checkRun.current) return;
      setCheck({
        me: me.json as ClientMe,
        connections: list.ok ? (list.json as ClientConnectionList).connections : null,
        connectionsError: list.ok ? null : failure(list),
      });
      setEdited(null);
    } catch {
      if (run === checkRun.current) setCheckError("Cannot reach the OBLIX API.");
    } finally {
      if (run === checkRun.current) setChecking(false);
    }
  }

  // A client's token is checked as soon as it is chosen (also when the token list arrives), so its
  // client and connections show without a click. Like useApi, this fetch starts from an effect.
  const checkChosen = useEffectEvent((id: number) => void checkToken({ tokenId: id }));
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (tokenId !== null) checkChosen(tokenId);
  }, [tokenId]);

  /** What the Summary of the answer needs to know about this request. */
  const context: SummaryContext | null = body && {
    supplier: option.slug,
    operation: op,
    request: body,
    asked: edited === null ? (opTemplate?.single ? ids.slice(0, 1) : ids) : null,
    nights: edited === null && opTemplate?.stay && !dateError ? stay.nights : null,
  };

  async function send() {
    if (!body || !context || !auth) return;
    const controller = new AbortController();
    abort.current = controller;
    const stop = stopwatch(setElapsed);
    setSending(true);
    setElapsed(0);
    setSendError(null);
    setReply(null);
    try {
      const result = await clientCall(path, auth, { method: "POST", body: JSON.stringify(body), signal: controller.signal });
      sent.current += 1;
      setReply({ reply: result, name: `${option.slug}-${op}`, n: sent.current, context });
    } catch {
      setSendError(controller.signal.aborted ? "Cancelled." : "Cannot reach the OBLIX API.");
    } finally {
      stop();
      abort.current = null;
      setSending(false);
    }
  }

  async function copySnippet() {
    try {
      await navigator.clipboard.writeText(snippet);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      setCopied(false);
    }
  }

  const scopes = check?.me.token.scopes ?? [];
  const missingScopes = check ? ["connections:read", "ops:availability", "ops:content"].filter((s) => !scopes.includes(s)) : [];

  return (
    <>
      <Card
        title="Client token"
        meta={
          source === "client"
            ? "OBLIX sends each call as the chosen token without showing its value; every call is in the audit log."
            : "Kept in this page only: not saved anywhere, and a reload clears it."
        }
      >
        <div className="flex flex-col gap-3">
          {canUseClientTokens ? (
            <div>
              <Segmented
                label="Token source"
                options={[
                  { value: "client", label: "Client's token" },
                  { value: "paste", label: "Paste a token" },
                ]}
                value={source}
                onChange={chooseSource}
              />
            </div>
          ) : null}
          <form
            className="flex flex-wrap items-end gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              if (auth) void checkToken(auth);
            }}
          >
            {source === "client" ? (
              <>
                <div className="min-w-55 flex-1">
                  <Field label="Client" htmlFor="pg-client">
                    <Select id="pg-client" value={pickedClient} onChange={(e) => chooseClient(e.target.value)}>
                      <option value="">Select client…</option>
                      {clients.data?.items.map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.client_code} — {c.client_name}
                          {c.status === "active" ? "" : ` (${c.status})`}
                        </option>
                      ))}
                    </Select>
                  </Field>
                </div>
                <div className="min-w-65 flex-1">
                  <Field label="Token" htmlFor="pg-token-id">
                    <Select
                      id="pg-token-id"
                      value={tokenId ?? ""}
                      disabled={clientTokens.length === 0}
                      onChange={(e) => {
                        setPickedToken(Number(e.target.value));
                        clearCheck();
                      }}
                    >
                      {clientTokens.length === 0 ? <option value="">{pickedClient && tokens.loading ? "Loading…" : "No active token"}</option> : null}
                      {clientTokens.map((t) => (
                        <option key={t.id} value={t.id}>
                          {t.token_name} · {t.display_prefix}…
                        </option>
                      ))}
                    </Select>
                  </Field>
                </div>
              </>
            ) : (
              <div className="min-w-65 flex-1">
                <Field label="Token" htmlFor="pg-token">
                  <PasswordInput
                    id="pg-token"
                    value={token}
                    onChange={(e) => changeToken(e.target.value)}
                    placeholder="oblix_..."
                    autoComplete="off"
                    spellCheck={false}
                  />
                </Field>
              </div>
            )}
            <Button type="submit" icon={KeyRound} disabled={!auth || checking}>
              {checking ? "Checking…" : "Check token"}
            </Button>
          </form>
          {source === "client" && pickedClient && tokens.data && !tokens.loading && clientTokens.length === 0 ? (
            <p className="text-[13px] text-ink-subtle">
              This client has no active token.{" "}
              <Link href={`/clients/${pickedClient}`} className="text-accent-text hover:underline">
                Issue one on the client page
              </Link>
              , then come back with its Playground button.
            </p>
          ) : null}
          {clientId !== null && !canUseClientTokens ? (
            <p className="text-[13px] text-ink-subtle">
              Using a client&apos;s token here needs the permission to manage client tokens; paste the token instead.
            </p>
          ) : null}
          <ErrorBanner message={source === "client" ? (clients.error ?? tokens.error) : null} />
          <ErrorBanner message={checkError} />
          {check ? (
            <div className="flex flex-col gap-2 text-[13px]">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-ink">{check.me.client_name}</span>
                <span className="font-mono text-ink-subtle">{check.me.client_code}</span>
                <EnvBadge env={check.me.environment} />
                <span className="text-ink-subtle">token {check.me.token.name}</span>
                {check.me.token.expires_at ? <span className="text-ink-subtle">expires {check.me.token.expires_at.slice(0, 10)}</span> : null}
              </div>
              <Chips items={scopes} />
              {check.connections ? (
                <p className="text-ink-subtle">
                  {check.connections.length
                    ? `${new Set(check.connections.map((c) => c.supplier)).size} supplier connection(s) for this token; the list below shows only those.`
                    : "This client has no connection in this environment; the list below shows every supplier."}
                </p>
              ) : (
                <p className="text-warn">
                  Could not list the connections ({check.connectionsError}); the list below shows every supplier.
                </p>
              )}
              {missingScopes.length ? <p className="text-warn">This token does not have {missingScopes.join(", ")}.</p> : null}
            </div>
          ) : null}
        </div>
      </Card>

      <div className="grid items-start gap-6 xl:grid-cols-2">
        <Card title="Request" meta={`POST ${path}`}>
          <div className="flex flex-col gap-4">
            <div className="flex flex-wrap items-end gap-3">
              <div className="min-w-[220px] flex-1">
                <Field label="Supplier" htmlFor="pg-supplier">
                  <Select id="pg-supplier" value={option.slug} onChange={(e) => chooseSupplier(e.target.value)}>
                    {options.map((o) => (
                      <option key={o.slug} value={o.slug}>
                        {o.name} ({o.slug})
                      </option>
                    ))}
                  </Select>
                </Field>
              </div>
              <Segmented
                label="Operation"
                options={choices.map((c) => ({ value: c, label: c.charAt(0).toUpperCase() + c.slice(1) }))}
                value={op}
                onChange={chooseOperation}
              />
            </div>
            {!allowed ? (
              <p className="text-[13px] text-warn">
                This token cannot run {op} on {option.slug} (no ops:{op} scope, or the supplier&apos;s capability is off): OBLIX will refuse it.
              </p>
            ) : null}
            {!template ? (
              <p className="text-[13px] text-ink-subtle">The Playground has no example for this supplier: write its body below.</p>
            ) : null}

            <Field
              label="Hotel ids"
              htmlFor="pg-ids"
              hint={
                <>
                  {ids.length} id(s); separate them with commas, spaces or new lines. {template?.codes}
                  {opTemplate?.single && ids.length > 1 ? (
                    <span className="text-warn"> One hotel per call: only {ids[0]} is sent.</span>
                  ) : null}
                </>
              }
            >
              <TextArea
                id="pg-ids"
                rows={3}
                value={idsText}
                onChange={(e) => setIdsText(e.target.value)}
                placeholder="1067, 1070"
                spellCheck={false}
                className="font-mono"
              />
            </Field>

            {opTemplate?.stay ? (
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <Field label="Check-in" htmlFor="pg-in">
                  <TextInput id="pg-in" type="date" value={checkIn} onChange={(e) => setCheckIn(e.target.value)} />
                </Field>
                <Field label="Check-out" htmlFor="pg-out">
                  <TextInput id="pg-out" type="date" value={checkOut} onChange={(e) => setCheckOut(e.target.value)} />
                </Field>
                <Field label="Rooms" htmlFor="pg-rooms">
                  <TextInput id="pg-rooms" type="number" min={1} max={9} value={roomsText} onChange={(e) => setRoomsText(e.target.value)} />
                </Field>
                <Field label="Adults per room" htmlFor="pg-adults">
                  <TextInput id="pg-adults" type="number" min={1} max={9} value={adultsText} onChange={(e) => setAdultsText(e.target.value)} />
                </Field>
              </div>
            ) : null}
            {opTemplate?.stay && dateError ? <p className="text-[13px] text-err-text">{dateError}</p> : null}

            {opTemplate?.notes?.length ? (
              <ul className="flex list-disc flex-col gap-1 pl-5 text-xs text-ink-subtle">
                {opTemplate.notes.map((n) => (
                  <li key={n}>{n}</li>
                ))}
              </ul>
            ) : null}

            <Field
              label="Body (JSON, the supplier's own shape)"
              htmlFor="pg-body"
              hint={
                edited !== null ? (
                  <span className="flex flex-wrap items-center gap-2">
                    Edited by hand: the fields above no longer change it.
                    <button type="button" onClick={() => setEdited(null)} className="inline-flex items-center gap-1 text-accent-text hover:underline">
                      <RotateCcw size={12} aria-hidden /> Rebuild from the fields
                    </button>
                  </span>
                ) : (
                  "Built from the fields above; the other values are examples you can change here."
                )
              }
            >
              <TextArea
                id="pg-body"
                rows={16}
                value={bodyText}
                onChange={(e) => setEdited(e.target.value)}
                spellCheck={false}
                className="font-mono text-xs leading-relaxed"
              />
            </Field>
            {bodyError ? <p className="text-[13px] text-err-text">{bodyError}</p> : null}

            <div className="flex flex-wrap items-center gap-3">
              <Button variant="primary" icon={Send} disabled={!canSend} onClick={() => void send()}>
                Send
              </Button>
              {sending ? (
                <>
                  <Button icon={CircleStop} onClick={() => abort.current?.abort()}>
                    Cancel
                  </Button>
                  <span className="text-[13px] text-ink-subtle tabular">Waiting for the supplier… {elapsed.toFixed(1)} s</span>
                </>
              ) : !auth ? (
                <span className="text-[13px] text-ink-subtle">{source === "client" ? "Choose a client token first." : "Enter the token first."}</span>
              ) : edited === null && ids.length === 0 ? (
                <span className="text-[13px] text-ink-subtle">Enter at least one hotel id.</span>
              ) : null}
            </div>
          </div>
        </Card>

        <Card
          title="Code"
          meta="The same request, to run elsewhere"
          action={
            <Button icon={copied ? Check : Copy} onClick={() => void copySnippet()}>
              {copied ? "Copied" : "Copy"}
            </Button>
          }
        >
          <div className="flex flex-col gap-3">
            <div className="flex flex-wrap items-center gap-3">
              <Segmented
                label="Language"
                options={[
                  { value: "python", label: "Python" },
                  { value: "curl", label: "curl" },
                ]}
                value={language}
                onChange={setLanguage}
              />
              <label className="ml-auto flex items-center gap-2 text-[13px] text-ink-subtle">
                <Switch
                  checked={source === "paste" && tokenInCode}
                  onChange={setTokenInCode}
                  label="Put the token in the code"
                  disabled={source === "client"}
                />
                Token in the code
              </label>
            </div>
            <pre className="max-h-[70vh] overflow-auto rounded-lg border border-line-field bg-sunken p-3 font-mono text-xs leading-relaxed whitespace-pre text-ink">
              {snippet}
            </pre>
            <p className="text-xs text-ink-subtle">
              {source === "client"
                ? "The code reads the token from the OBLIX_TOKEN environment variable: OBLIX does not keep a client token's value."
                : snippetToken
                ? "The code holds the real token: do not paste it where others can read it."
                : "The code reads the token from the OBLIX_TOKEN environment variable, so it is safe to share."}{" "}
              The timeout is {CLIENT_TIMEOUT} s: above the connection timeout, so OBLIX answers first.
            </p>
          </div>
        </Card>
      </div>

      <Card title="Response" meta={reply ? `${reply.name}` : undefined}>
        {sendError ? (
          <ErrorBanner message={sendError} />
        ) : reply ? (
          <ResponseView key={reply.n} reply={reply.reply} name={reply.name} context={reply.context} />
        ) : sending ? (
          <Loading rows={5} label="Waiting for the answer" />
        ) : (
          <EmptyState title="No request sent yet">Choose a supplier, enter hotel ids and press Send.</EmptyState>
        )}
      </Card>
    </>
  );
}
