"use client";

import { Check, Copy, TriangleAlert } from "lucide-react";
import { useState } from "react";

import { EnvBadge } from "@/components/StatusPill";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import type { TokenCreated } from "@/types/governance";

/** Shows a newly issued or rotated token exactly once. The copy this tab keeps for the Playground is in issuedTokens. */
export function RawTokenModal({ created, onClose }: { created: TokenCreated | null; onClose: () => void }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    if (!created) return;
    try {
      await navigator.clipboard.writeText(created.raw_token);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  function close() {
    setCopied(false);
    onClose();
  }

  return (
    <Modal open={created !== null} title="Copy the new token" description="This is the only time the full token is shown." onClose={close}>
      {created ? (
        <div className="flex flex-col gap-4">
          <div className="flex flex-wrap items-center gap-2 text-[13px] text-ink-subtle">
            <span className="font-mono text-ink-muted">{created.token.client_code}</span>
            <span aria-hidden>·</span>
            <span>{created.token.token_name}</span>
            <EnvBadge env={created.token.environment} />
          </div>
          <div className="flex items-stretch overflow-hidden rounded-lg border border-line-field bg-canvas">
            <code className="min-w-0 flex-1 px-3 py-3 font-mono text-xs break-all text-accent-text select-all">{created.raw_token}</code>
            <button
              type="button"
              onClick={() => void copy()}
              className="flex shrink-0 items-center gap-1.5 border-l border-line-field px-3 text-xs text-ink-subtle transition-colors hover:bg-raised hover:text-ink"
            >
              {copied ? <Check size={14} className="text-ok-text" aria-hidden /> : <Copy size={14} aria-hidden />}
              {copied ? "Copied" : "Copy"}
            </button>
          </div>
          <p className="flex gap-2 rounded-lg border border-warn/25 bg-warn/10 px-3 py-2.5 text-[13px] text-warn">
            <TriangleAlert size={15} className="mt-0.5 shrink-0" aria-hidden />
            Store it in the consuming application&apos;s secret store now. OBLIX keeps only a hash and cannot show it again.
          </p>
          <p className="text-[13px] text-ink-subtle">
            This tab also keeps it for the client&apos;s Playground button, until you close the tab or sign out.
          </p>
          <div className="flex justify-end">
            <Button variant="primary" onClick={close}>
              I have stored it
            </Button>
          </div>
        </div>
      ) : null}
    </Modal>
  );
}
