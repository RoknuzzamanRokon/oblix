/** Text the Playground shows: request bodies, the Python and curl snippets, and XML views. */

const INLINE_WIDTH = 72;

function isPrimitive(value: unknown): boolean {
  return value === null || typeof value !== "object";
}

/** JSON with 2-space indent; short lists of plain values stay on one line. */
export function prettyJson(value: unknown, indent = 0): string {
  if (isPrimitive(value)) return JSON.stringify(value) ?? "null";
  const pad = "  ".repeat(indent + 1);
  const end = "  ".repeat(indent);
  if (Array.isArray(value)) {
    if (value.length === 0) return "[]";
    if (value.every(isPrimitive)) {
      const line = `[${value.map((v) => JSON.stringify(v)).join(", ")}]`;
      if (line.length <= INLINE_WIDTH) return line;
    }
    return `[\n${value.map((v) => pad + prettyJson(v, indent + 1)).join(",\n")}\n${end}]`;
  }
  const entries = Object.entries(value as Record<string, unknown>);
  if (entries.length === 0) return "{}";
  return `{\n${entries.map(([k, v]) => `${pad}${JSON.stringify(k)}: ${prettyJson(v, indent + 1)}`).join(",\n")}\n${end}}`;
}

/** The same value as a Python literal (True / False / None), 4-space indent. */
export function pythonLiteral(value: unknown, indent = 0): string {
  if (value === null || value === undefined) return "None";
  if (value === true) return "True";
  if (value === false) return "False";
  if (typeof value === "number") return Number.isFinite(value) ? String(value) : "None";
  if (typeof value === "string") return JSON.stringify(value);
  const pad = "    ".repeat(indent + 1);
  const end = "    ".repeat(indent);
  if (Array.isArray(value)) {
    if (value.length === 0) return "[]";
    if (value.every(isPrimitive)) {
      const line = `[${value.map((v) => pythonLiteral(v)).join(", ")}]`;
      if (line.length <= INLINE_WIDTH) return line;
    }
    return `[\n${value.map((v) => pad + pythonLiteral(v, indent + 1)).join(",\n")},\n${end}]`;
  }
  const entries = Object.entries(value as Record<string, unknown>);
  if (entries.length === 0) return "{}";
  return `{\n${entries.map(([k, v]) => `${pad}${JSON.stringify(k)}: ${pythonLiteral(v, indent + 1)}`).join(",\n")},\n${end}}`;
}

export type Snippet = {
  url: string;
  /** The real token, or null to read it from $OBLIX_TOKEN. */
  token: string | null;
  body: unknown;
  /** Client-side timeout in seconds: above the connection timeout. */
  timeout: number;
};

function shellQuote(text: string): string {
  return `'${text.replace(/'/g, `'\\''`)}'`;
}

export function curlSnippet({ url, token, body, timeout }: Snippet): string {
  const auth = token ? shellQuote(`Authorization: Bearer ${token}`) : '"Authorization: Bearer $OBLIX_TOKEN"';
  const lines = [
    ...(token ? [] : ["# First: export OBLIX_TOKEN='oblix_...'"]),
    `curl -sS -X POST ${shellQuote(url)} \\`,
    `  -H ${auth} \\`,
    `  -H 'Content-Type: application/json' \\`,
    `  --max-time ${timeout} \\`,
    `  -w '\\nHTTP %{http_code} in %{time_total} s\\n' \\`,
    `  -d ${shellQuote(prettyJson(body))}`,
  ];
  return lines.join("\n");
}

export function pythonSnippet({ url, token, body, timeout }: Snippet): string {
  return [
    "# pip install requests",
    "import json",
    ...(token ? [] : ["import os"]),
    "",
    "import requests",
    "",
    `URL = ${JSON.stringify(url)}`,
    token ? `TOKEN = ${JSON.stringify(token)}` : 'TOKEN = os.environ["OBLIX_TOKEN"]',
    "",
    `body = ${pythonLiteral(body)}`,
    "",
    "response = requests.post(",
    "    URL,",
    '    headers={"Authorization": f"Bearer {TOKEN}"},',
    "    json=body,",
    `    timeout=${timeout},`,
    ")",
    'print(response.status_code, f"{response.elapsed.total_seconds():.1f} s")',
    "print(json.dumps(response.json(), indent=2, ensure_ascii=False))",
  ].join("\n");
}

/* ---------- XML view of xml_to_dict's JSON ("@name" attributes, "#text" text) ---------- */

/** True when the answer came from XML: it has "@attribute" or "#text" keys. */
export function looksLikeXml(value: unknown): boolean {
  const stack: unknown[] = [value];
  let seen = 0;
  while (stack.length && seen < 20_000) {
    const item = stack.pop();
    seen += 1;
    if (Array.isArray(item)) {
      stack.push(...item);
    } else if (item && typeof item === "object") {
      for (const [k, v] of Object.entries(item)) {
        if (k.startsWith("@") || k === "#text") return true;
        stack.push(v);
      }
    }
  }
  return false;
}

function escapeText(text: string): string {
  return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function escapeAttr(text: string): string {
  return escapeText(text).replace(/"/g, "&quot;");
}

function tagName(key: string): string {
  const name = key.replace(/[^A-Za-z0-9_.:-]/g, "_");
  return /^[A-Za-z_]/.test(name) ? name : `_${name}`;
}

function scalar(value: unknown): string {
  return value === null || value === undefined ? "" : String(value);
}

function element(key: string, value: unknown, depth: number, out: string[]): void {
  if (Array.isArray(value)) {
    for (const item of value) element(key, item, depth, out);
    return;
  }
  const pad = "  ".repeat(depth);
  const tag = tagName(key);
  if (value === null || typeof value !== "object") {
    const text = scalar(value);
    out.push(text ? `${pad}<${tag}>${escapeText(text)}</${tag}>` : `${pad}<${tag}/>`);
    return;
  }
  const entries = Object.entries(value as Record<string, unknown>);
  const attrs = entries
    .filter(([k]) => k.startsWith("@"))
    .map(([k, v]) => ` ${tagName(k.slice(1))}="${escapeAttr(scalar(v))}"`)
    .join("");
  const text = scalar((value as Record<string, unknown>)["#text"]);
  const children = entries.filter(([k]) => !k.startsWith("@") && k !== "#text");
  if (children.length === 0) {
    out.push(text ? `${pad}<${tag}${attrs}>${escapeText(text)}</${tag}>` : `${pad}<${tag}${attrs}/>`);
    return;
  }
  out.push(`${pad}<${tag}${attrs}>`);
  if (text) out.push(`${pad}  ${escapeText(text)}`);
  for (const [k, v] of children) {
    if (k === "#sequence" && Array.isArray(v)) {
      for (const part of v) if (part && typeof part === "object") for (const [pk, pv] of Object.entries(part)) element(pk, pv, depth + 1, out);
    } else {
      element(k, v, depth + 1, out);
    }
  }
  out.push(`${pad}</${tag}>`);
}

/** The XML that xml_to_dict read, rebuilt: same elements and attributes, not the same bytes. */
export function toXml(value: unknown): string {
  const out: string[] = ['<?xml version="1.0" encoding="utf-8"?>'];
  const entries = value && typeof value === "object" && !Array.isArray(value) ? Object.entries(value) : [];
  if (entries.length === 1 && !Array.isArray(entries[0][1])) {
    element(entries[0][0], entries[0][1], 0, out);
  } else {
    out.push("<data>");
    if (Array.isArray(value)) for (const item of value) element("item", item, 1, out);
    else if (entries.length) for (const [k, v] of entries) element(k, v, 1, out);
    else out.push(`  ${escapeText(scalar(value))}`);
    out.push("</data>");
  }
  return out.join("\n");
}
