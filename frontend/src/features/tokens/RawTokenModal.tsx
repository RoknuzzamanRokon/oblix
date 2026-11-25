"use client";

import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import type { TokenCreated } from "@/types/governance";

/** Shows a freshly issued token exactly once. The value lives only in memory. */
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

  return (
    <Modal
      open={created !== null}
      title="Copy the new client token"
      onClose={() => {
        setCopied(false);
        onClose();
      }}
    >
      {created ? (
        <div className="space-y-4">
          <p className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800">
            This is the only time the full token is shown. Store it in the consuming application&apos;s secret store.
            OBLIX keeps only a hash.
          </p>
          <div>
            <p className="mb-1 text-xs text-slate-500">
              {created.token.client_code} · {created.token.token_name} · {created.token.environment}
            </p>
            <code className="block break-all rounded-md bg-ink-950 px-3 py-3 font-mono text-xs text-core-400 select-all">
              {created.raw_token}
            </code>
          </div>
          <div className="flex justify-between">
            <Button variant="secondary" onClick={() => void copy()}>
              {copied ? "Copied" : "Copy to clipboard"}
            </Button>
            <Button
              onClick={() => {
                setCopied(false);
                onClose();
              }}
            >
              I have stored it
            </Button>
          </div>
        </div>
      ) : null}
    </Modal>
  );
}
