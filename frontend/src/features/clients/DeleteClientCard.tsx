"use client";

import { Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Card } from "@/components/Card";
import { Button } from "@/components/ui/Button";
import { ErrorBanner } from "@/components/ui/Feedback";
import { Field, TextInput } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { apiFetch, errorMessage } from "@/lib/api";
import type { Client } from "@/types/registry";

/** Super admins only (clients.delete). Deletes the client with everything it owns. OBLIX refuses
 * it unless the client is disabled and the client code is sent as confirmation. */
export function DeleteClientCard({ client }: { client: Client }) {
  const router = useRouter();
  const disabled = client.status === "disabled";
  const [open, setOpen] = useState(false);
  const [typed, setTyped] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function close() {
    setOpen(false);
    setTyped("");
    setError(null);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (typed !== client.client_code) return;
    setBusy(true);
    setError(null);
    try {
      await apiFetch<void>(`/api/v1/admin/clients/${client.id}?confirm=${encodeURIComponent(client.client_code)}`, { method: "DELETE" });
      router.push("/clients");
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <Card title="Delete client">
      <p className="text-[13px] text-ink-muted">
        Deletes the client with its connections, supplier credentials, API tokens and request logs. The audit log is kept.
        {disabled ? null : " Only a disabled client can be deleted: set its status to Disabled first."}
      </p>
      <div className="mt-3">
        <Button variant="danger" icon={Trash2} disabled={!disabled} onClick={() => setOpen(true)}>
          Delete client…
        </Button>
      </div>
      <Modal
        open={open}
        title={`Delete ${client.client_name}?`}
        description="The client, its connections, supplier credentials, API tokens and request logs are permanently deleted. This cannot be undone."
        onClose={close}
      >
        <form onSubmit={submit} className="flex flex-col gap-4">
          <Field label={`Type the client code ${client.client_code} to confirm`} htmlFor="delete_client_code">
            <TextInput
              id="delete_client_code"
              className="font-mono"
              autoComplete="off"
              value={typed}
              onChange={(e) => setTyped(e.target.value)}
              placeholder={client.client_code}
            />
          </Field>
          <ErrorBanner message={error} />
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={close}>
              Cancel
            </Button>
            <Button type="submit" variant="danger" icon={Trash2} disabled={busy || typed !== client.client_code}>
              {busy ? "Deleting…" : "Delete client"}
            </Button>
          </div>
        </form>
      </Modal>
    </Card>
  );
}
